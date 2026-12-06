# ServiceMate

## Multilingual intent parser

`llm.parse_intent(message, context=None)` accepts English, Hindi and Hinglish
and returns a Pydantic `ParsedIntent`. It uses a single Chat Completions request
for language detection, intent classification and entity extraction.

Use Python 3.10+ and install dependencies with `python -m pip install -r requirements.txt`.
Set `SERVICEMATE_LLM_MODEL` and `SERVICEMATE_LLM_API_KEY` in the process environment.
Select a model that supports JSON object responses. The optional
`SERVICEMATE_LLM_BASE_URL` defaults to `https://api.openai.com/v1`.
See `.env.example` for the variable names. Load any local environment file
before starting Python.

```python
from llm import NLPError, parse_intent

try:
    result = parse_intent("Mujhe kal clubhouse book karna hai.", {
        "resident_id": "R101", "reference_date": "2026-12-01",
    })
except NLPError as error:
    print(error)
else:
    print(result.model_dump(mode="json", exclude_none=True))
```

Pass only the relevant conversation context. Both message and context go to
the configured provider. Relative dates default to the current date in India.
The result includes intent, language, resident ID, entities, missing fields,
optional confidence and token usage. The agent can branch on `next_action`:

- `clarify` shows the clarification question, including for incomplete time slots.
- `confirm` asks the resident to confirm a complete booking, cancellation or complaint.
- `route` identifies a request ready for the corresponding backend tool.
- `unsupported` indicates a request outside the helpdesk's scope.

Availability can be checked by date. Booking requires an exact start and end
time. An extracted resident ID is a claim. The agent must verify it against
the authenticated resident before accessing records or executing a tool.
Invalid model JSON raises `InvalidResponse`. Timeouts and HTTP errors raise
`ProviderError`. Missing credentials raise `ConfigurationError`. All three
inherit from `NLPError`.

### NLP tests and evaluation

Run `python -m pytest -q tests/test_intent_parser.py`. The development run on
Python 3.12 passed all 27 tests in 0.99 seconds. Simulated provider responses
exercise validation and routing for all 13 labeled messages in
`tests/nlp_cases.jsonl` (6 English, 3 Hindi and 4 Hinglish).

With provider credentials, run `python -m llm.evaluate` to send those same
messages to the model. The benchmark fixes the reference date to December 1,
2026. It reports intent accuracy, exact key/value entity precision and recall
(including resident IDs), schema-valid response rate, mean end-to-end latency
and total tokens where reported. Exact matching can penalize equivalent
complaint descriptions. Provider failures count as unsuccessful cases.
The live run stopped before inference because provider credentials were
unavailable, so live quality, latency and token usage remain unmeasured.

## Database backend tools

The `tools` package provides resident-scoped operations for clubhouse bookings,
maintenance complaints, dues, payment history and resident details. Each
operation returns a dictionary with `success`, `message`, `data` and `error`.
Pass the authenticated resident ID from the application context; do not use an
ID supplied only by the language model. Booking and cancellation also require
`confirmed=True` after the resident confirms the action.

```python
from tools import book_clubhouse, get_pending_dues

booking = book_clubhouse(
    "R101", "2027-01-05", "16:00", "18:00", confirmed=True
)
dues = get_pending_dues("R101")
```

Run the backend and intent-parser tests with `python -m pytest -q`.

For complaints, keep one application-generated `request_id` per pending
report in conversation state. After the resident confirms, pass
`confirmed=True` and that ID to `raise_complaint`. Reuse the ID on retries,
including after restart. The tool returns the existing complaint for the same
resident and details. A new report gets a new ID, even for the same issue.

Booking and exact availability checks compare the slot start with India local
time. A vague availability request such as “kal evening” returns that date’s
full schedule. The agent can show the booked times and ask for an exact
interval before reporting whether a particular slot is free.
