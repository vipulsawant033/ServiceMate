# Evaluation and integration verification

## Offline verification

On December 10, 2026, `python -m pytest -q` passed all 99 tests in 11.57 seconds
on Python 3.12.7. The live runner's `--dry-run` also completed successfully.
No API key or model was configured for a fresh live comparison.

Run `python -m pytest -q` after installing `requirements.txt`. The suite includes
real Pydantic date parsing through agent confirmation and SQLite, follow-up
entity merging, resident-scoped memory consent/update/delete, pending-state
restart, failed-tool recovery, and Streamlit schedule rendering.

Only model responses are simulated in these regression tests. Their pass rate
measures code behavior and does not establish live model accuracy.

## Live prompt and model comparisons

The fixed NLP workload has 48 cases. It includes 16 English/Hinglish pairs
with matched intent/entity labels. Twenty cases are labeled Hinglish, exceeding
30% of the workload. Hard-case categories include missing details, multiple
requests, ambiguous requests and unsupported requests. All dates are evaluated
against January 1, 2027. Integrated workflow tests live in the automated suite.

Set the provider key in `.env` and choose two model identifiers supported by
that provider. The runner loads the environment file automatically.

```powershell
python -m evaluation.run_evaluation --dry-run
python -m evaluation.run_evaluation --models MODEL_A MODEL_B --prompts zero_shot few_shot --repeats 3
```

Replace MODEL_A and MODEL_B with actual identifiers. For models that accept
temperature, add `--temperatures 0 0.5`. Unsupported settings are recorded as
failures. Each matrix cell uses the same sequential workload, with batch size 1.
The zero-shot prompt defines the schema, scope and context behavior. Few-shot
adds examples for multilingual requests, missing details and preference recall.

Each run creates a new directory under `evaluation_results/` containing:

- `manifest.json` with the model, strategy, temperature, reference date,
  dependency versions, commit, workload hash and prompt-source hash.
- `calls.jsonl` with append-only LLM attempt metadata, token usage when available
  and case IDs. Request text and resident details are excluded.
- `results.jsonl` with append-only synthetic case outputs and timing.
- `evaluation_results.csv` and `metrics.json` derived from those results.

Preserve the original JSONL files for submission. Optional application-wide
call metadata can be enabled with `SERVICEMATE_LOG_PATH`. Each executed backend
tool is recorded with its name, latency and outcome, without its arguments.

## Metric definitions

Intent accuracy counts every attempted case in its denominator. Failed calls
are incorrect predictions. Language and hard-case breakdowns use the same rule.
Schema validity is the share that returned a validated parser object.

Entity precision and recall use exact key/value matches for paired cases with
entity annotations. Equivalent vague-time wording can be penalized. Correct
intent alone does not prove that clarification, authorization or database state
is correct, which is why workflow tests are also required.

Latency is measured end-to-end with perf_counter and includes rate-limit
retries. Token totals are reported only where the provider supplies usage.
Input and output tokens are retained in call metadata. Use the actual chosen
model's dated per-token prices to calculate monetary cost. Paired-language
summaries compare accuracy, measured latency and token totals over the matched
workload.

## Evidence limits

The CSV and metrics at the root of `evaluation_results/` are the team's earlier
16-case run from before these integration fixes. They are retained as historical
evidence. Their 100% intent classification result does not validate this branch.

Live comparisons need configured provider credentials and actual model IDs.
The dry run and automated tests exercise configuration, evidence persistence
and metric calculations. New live accuracy, prompt-improvement effects,
generation-setting effects, optimisation savings and monthly costs must come
from fresh runs. The team report still needs orchestration and memory baseline
comparisons, response-quality assessment and Prayogshala screenshots.
