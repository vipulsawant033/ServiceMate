"""Reproducible live NLP runs with append-only evidence and explicit configuration."""

import argparse
import csv
import hashlib
import json
import os
import platform
import subprocess
import time
import uuid
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

from dotenv import load_dotenv

from evaluation.metrics import calculate_metrics
from evaluation.test_cases import TEST_CASES
from llm import ConfigurationError, ProviderError, parse_intent

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "evaluation_results"


def parse_with_retry(query, max_retries=3):
    """Retry rate-limited reads with bounded backoff."""
    for attempt in range(max_retries):
        try:
            return parse_intent(query, {"resident_id": "R101", "reference_date": "2027-01-01"})
        except ProviderError as exc:
            if "429" not in str(exc) or attempt == max_retries - 1:
                raise
            time.sleep(attempt + 1)


def run_evaluation(output_dir=None, cases=None):
    """Run the fixed synthetic workload, preserving each attempt and final result."""
    cases = TEST_CASES if cases is None else cases
    if not cases:
        raise ValueError("An evaluation needs at least one case.")
    if not os.environ.get("SERVICEMATE_LLM_API_KEY") or not os.environ.get("SERVICEMATE_LLM_MODEL"):
        raise ConfigurationError("Configure SERVICEMATE_LLM_API_KEY and SERVICEMATE_LLM_MODEL before a live run.")
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:8]
    destination = Path(output_dir or OUTPUT_DIR) / run_id
    destination.mkdir(parents=True, exist_ok=False)
    source = subprocess.run(["git", "rev-parse", "HEAD"], cwd=BASE_DIR, capture_output=True, text=True)
    manifest = {
        "run_id": run_id, "model": os.environ["SERVICEMATE_LLM_MODEL"],
        "prompt_strategy": os.environ.get("SERVICEMATE_LLM_PROMPT", "zero_shot"),
        "temperature": os.environ.get("SERVICEMATE_LLM_TEMPERATURE") or None,
        "reference_date": "2027-01-01", "cases": len(cases), "batch_size": 1,
        "python": platform.python_version(),
        "libraries": {name: version(name) for name in ("pydantic", "httpx", "python-dotenv")},
        "commit": source.stdout.strip(),
        "workload_sha256": hashlib.sha256(json.dumps(cases, sort_keys=True).encode()).hexdigest(),
        "prompt_sha256": hashlib.sha256((BASE_DIR / "llm/prompts.py").read_bytes()).hexdigest(),
        "measurement": "One synchronous request at a time; latency includes rate-limit retries.",
    }
    (destination / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    saved = {key: os.environ.get(key) for key in ("SERVICEMATE_LOG_PATH", "SERVICEMATE_CASE_ID")}
    os.environ["SERVICEMATE_LOG_PATH"] = str(destination / "calls.jsonl")
    results = []
    try:
        with (destination / "results.jsonl").open("x", encoding="utf-8") as evidence:
            for case in cases:
                os.environ["SERVICEMATE_CASE_ID"] = case["id"]
                started = time.perf_counter()
                try:
                    parsed = parse_with_retry(case["query"])
                    data = parsed.model_dump(mode="json")
                    predicted, status, error = parsed.intent, "success", ""
                except Exception as exc:
                    predicted, status, error, data = "error", "error", type(exc).__name__, {}
                row = {
                    "test_id": case["id"], "pair_id": case.get("pair_id"),
                    "query": case["query"], "language": case["language"],
                    "category": case.get("category", "standard"),
                    "expected_intent": case["expected_intent"],
                    "expected_entities": case.get("expected_entities"),
                    "predicted_intent": predicted, "correct": predicted == case["expected_intent"],
                    "latency_seconds": time.perf_counter() - started,
                    "total_tokens": data.get("total_tokens"), "status": status, "error": error,
                    "parsed_output": json.dumps(data, ensure_ascii=False),
                }
                evidence.write(json.dumps(row, ensure_ascii=False) + "\n")
                evidence.flush()
                results.append(row)
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
    metrics = calculate_metrics(results)
    paired = [row for row in results if row["pair_id"]]
    metrics["paired_language_comparison"] = {
        language: calculate_metrics([row for row in paired if row["language"] == language])
        for language in sorted({row["language"] for row in paired})
    }
    with (destination / "evaluation_results.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)
    (destination / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps({"directory": str(destination), "metrics": metrics}, indent=2))
    return results, metrics


def main():
    """Compare requested models and prompt strategies without overwriting prior runs."""
    load_dotenv(BASE_DIR / ".env")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", nargs="+", default=[os.environ.get("SERVICEMATE_LLM_MODEL", "")])
    parser.add_argument("--prompts", nargs="+", choices=["zero_shot", "few_shot"],
                        default=["zero_shot", "few_shot"])
    parser.add_argument("--temperatures", nargs="+", default=[os.environ.get("SERVICEMATE_LLM_TEMPERATURE", "")])
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    if args.dry_run:
        print(json.dumps({"cases": len(TEST_CASES), "models": args.models, "prompts": args.prompts,
                          "temperatures": args.temperatures, "repeats": args.repeats}, indent=2))
        return
    for model in args.models:
        for prompt in args.prompts:
            for temperature in args.temperatures:
                os.environ.update(SERVICEMATE_LLM_MODEL=model, SERVICEMATE_LLM_PROMPT=prompt,
                                  SERVICEMATE_LLM_TEMPERATURE=temperature)
                for _ in range(args.repeats):
                    run_evaluation(args.output_dir)


if __name__ == "__main__":
    main()
