"""Check evidence, failure denominators and controlled multilingual comparisons."""

import json

import pytest

from evaluation.metrics import calculate_metrics
from evaluation.run_evaluation import run_evaluation
from evaluation.test_cases import TEST_CASES
from llm import client, ConfigurationError
from telemetry import record_call


def test_failed_calls_count_in_accuracy():
    rows = [
        {"status": "success", "language": "English", "expected_intent": "ambiguous",
         "predicted_intent": "ambiguous", "latency_seconds": 1},
        {"status": "error", "language": "Hinglish", "expected_intent": "ambiguous",
         "predicted_intent": "error", "latency_seconds": 3},
    ]
    metrics = calculate_metrics(rows)
    assert metrics["intent_accuracy_percent"] == 50
    assert metrics["language_wise_accuracy"]["Hinglish"] == 0
    assert metrics["average_latency_seconds"] == 2
    assert calculate_metrics([])["intent_accuracy_percent"] == 0


def test_benchmark_pairs_and_size():
    assert len(TEST_CASES) >= 30
    mixed = [case for case in TEST_CASES if case["language"] == "Hinglish"]
    assert len(mixed) / len(TEST_CASES) >= .3
    for case in TEST_CASES:
        if case.get("pair_id"):
            pair = [other for other in TEST_CASES if other.get("pair_id") == case["pair_id"]]
            assert len(pair) == 2
            assert {other["language"] for other in pair} == {"English", "Hinglish"}
            assert pair[0]["expected_entities"] == pair[1]["expected_entities"]


def test_evidence_runs_are_preserved_and_reproducible(tmp_path, monkeypatch):
    monkeypatch.setenv("SERVICEMATE_LLM_MODEL", "synthetic-test-model")
    monkeypatch.setenv("SERVICEMATE_LLM_API_KEY", "synthetic-test-key")
    monkeypatch.delenv("SERVICEMATE_LOG_PATH", raising=False)
    monkeypatch.setattr(client, "complete", lambda _: (
        json.dumps({"intent": "ambiguous", "language": "english", "entities": {}}), 12))
    cases = [{"id": "test-case", "query": "Help?", "expected_intent": "ambiguous", "language": "English"}]
    for _ in range(2):
        run_evaluation(tmp_path, cases)
    runs = list(tmp_path.iterdir())
    assert len(runs) == 2
    for run in runs:
        evidence = [json.loads(row) for row in (run / "results.jsonl").read_text().splitlines()]
        metrics = json.loads((run / "metrics.json").read_text())
        assert metrics["reported_total_tokens"] == 12
        assert metrics["intent_accuracy_percent"] == calculate_metrics(evidence)["intent_accuracy_percent"]
        assert json.loads((run / "manifest.json").read_text())["model"] == "synthetic-test-model"
    assert "SERVICEMATE_LOG_PATH" not in __import__("os").environ


def test_log_contains_metadata_only(tmp_path, monkeypatch):
    path = tmp_path / "calls.jsonl"
    monkeypatch.setenv("SERVICEMATE_LOG_PATH", str(path))
    record_call("tool", tool_name="get_pending_dues", status="success")
    record_call("llm", model="synthetic-test-model", usage={"total_tokens": 10})
    rows = [json.loads(row) for row in path.read_text().splitlines()]
    assert len(rows) == 2
    assert all("resident_id" not in row and "arguments" not in row for row in rows)


def test_no_credentials_create_no_results(tmp_path, monkeypatch):
    monkeypatch.delenv("SERVICEMATE_LLM_API_KEY", raising=False)
    with pytest.raises(ConfigurationError):
        run_evaluation(tmp_path)
    assert list(tmp_path.iterdir()) == []
