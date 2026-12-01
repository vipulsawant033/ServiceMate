"""Run the NLP-only live benchmark with python -m llm.evaluate."""

import json
from pathlib import Path
from statistics import mean
from time import perf_counter

from . import ConfigurationError, InvalidResponse, ProviderError, parse_intent

DATA = Path(__file__).resolve().parents[1] / "tests" / "nlp_cases.jsonl"


def evaluate() -> dict:
    """Score exact entity key/value pairs, counting failures as missed predictions."""
    cases = [json.loads(line) for line in DATA.read_text(encoding="utf-8").splitlines()]
    valid = correct = expected = predicted = matched = provider_errors = 0
    tokens, elapsed = [], []
    for case in cases:
        gold = dict(case["entities"])
        if "resident_id" in case:
            gold["resident_id"] = case["resident_id"]
        expected += len(gold)
        start = perf_counter()
        try:
            result = parse_intent(case["message"], {"reference_date": "2026-12-01"})
        except ProviderError:
            provider_errors += 1
            continue
        except InvalidResponse:
            continue
        finally:
            elapsed.append(perf_counter() - start)
        valid += 1
        correct += result.intent == case["intent"]
        actual = result.entities.model_dump(mode="json", exclude_none=True)
        if result.resident_id:
            actual["resident_id"] = result.resident_id
        predicted += len(actual)
        matched += len(actual.items() & gold.items())
        if result.total_tokens is not None:
            tokens.append(result.total_tokens)
    return {"cases": len(cases), "intent_accuracy": correct / len(cases),
            "entity_precision": matched / predicted if predicted else None,
            "entity_recall": matched / expected, "schema_valid_rate": valid / len(cases),
            "provider_errors": provider_errors, "mean_latency_s": mean(elapsed),
            "reported_tokens": sum(tokens) if tokens else None, "cases_with_usage": len(tokens)}


if __name__ == "__main__":
    try:
        print(json.dumps(evaluate(), indent=2))
    except ConfigurationError as exc:
        raise SystemExit(str(exc)) from None
