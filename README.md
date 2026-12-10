# ServiceMate

## Run the integrated application

From the repository root, create and activate a Python environment, install the
dependencies, and initialize the synthetic database.

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m database.db
python -m database.seed
Copy-Item .env.example .env
python -m streamlit run app.py
```

Before launching, fill in the provider key and model in `.env`. The UI loads
this file automatically. Use `python -m pytest -q` for the offline regression
suite, including real Streamlit entry-point tests with synthetic data and
simulated model responses.

The agent retains a partial request and the latest eight turns for follow-ups.
Before dispatch, it selects arguments from the registered tool's contract.
Booking dates and times can remain in conversation context while a cancellation
uses only its booking ID and explicit confirmation. Saved pending actions from
earlier app versions are filtered again when confirmed.
It retrieves up to ten resident-scoped preferences. Ask “Remember that I prefer
evening slots” and confirm to save a preference. “What do you remember about me?”
shows preference IDs. Ask to update or forget a preference by ID, then confirm.
Updates and deletions clear cached conversation copies of old facts in the same
database transaction.

Confirmed clubhouse bookings run a bounded availability → booking → details
sequence. An unavailable slot stops the sequence and asks for another time.
Transient failures preserve pending confirmation and complaint request IDs for
retry. A timed-out write requires checking status before another submission.

See [the evaluation guide](docs/evaluation.md) for prompt/model comparisons,
paired multilingual cases and append-only evidence.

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
