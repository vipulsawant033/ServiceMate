"""Metrics whose denominators include failed calls."""

import json


def calculate_metrics(results):
    """Aggregate all cases, including failures, with language and hard-case breakdowns."""
    total = len(results)
    successful = [row for row in results if row["status"] == "success"]
    correct = sum(row["expected_intent"] == row["predicted_intent"] for row in successful)
    entity_expected = entity_predicted = entity_matched = 0
    for row in results:
        expected = row.get("expected_entities")
        if expected is None:
            continue
        parsed = json.loads(row["parsed_output"])
        actual = {key: value for key, value in parsed.get("entities", {}).items() if value is not None}
        entity_expected += len(expected)
        entity_predicted += len(actual)
        entity_matched += sum(actual.get(key) == value for key, value in expected.items())

    breakdowns = {}
    for field in ("language", "category"):
        breakdowns[field] = {}
        for label in sorted({row.get(field, "standard") for row in results}):
            rows = [row for row in results if row.get(field, "standard") == label]
            matches = sum(row["status"] == "success" and row["predicted_intent"] == row["expected_intent"]
                          for row in rows)
            breakdowns[field][label] = round(100 * matches / len(rows), 2)
    tokens = [row["total_tokens"] for row in results if row.get("total_tokens") is not None]
    return {
        "total_test_cases": total, "successful_calls": len(successful),
        "failed_calls": total - len(successful), "correct_predictions": correct,
        "incorrect_predictions": total - correct,
        "intent_accuracy_percent": round(100 * correct / total, 2) if total else 0,
        "schema_valid_percent": round(100 * len(successful) / total, 2) if total else 0,
        "average_latency_seconds": round(sum(row["latency_seconds"] for row in results) / total, 3) if total else 0,
        "language_wise_accuracy": breakdowns["language"],
        "category_wise_accuracy": breakdowns["category"],
        "entity_precision": entity_matched / entity_predicted if entity_predicted else None,
        "entity_recall": entity_matched / entity_expected if entity_expected else None,
        "reported_total_tokens": sum(tokens) if tokens else None,
        "cases_with_token_usage": len(tokens),
    }
