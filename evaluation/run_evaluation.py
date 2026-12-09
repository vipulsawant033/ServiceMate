
import csv
import json
import time
from pathlib import Path

# Resolve project root and load environment variables first
BASE_DIR = Path(__file__).resolve().parent.parent

from dotenv import load_dotenv

load_dotenv(dotenv_path=BASE_DIR / ".env")

# Import application modules only after loading .env
from evaluation.test_cases import TEST_CASES
from evaluation.metrics import calculate_metrics
from llm.intent_parser import parse_intent


OUTPUT_DIR = BASE_DIR / "evaluation_results"
OUTPUT_DIR.mkdir(exist_ok=True)

def parse_with_retry(query, max_retries=3):
    for attempt in range(max_retries):
        try:
            return parse_intent(query)

        except Exception as exc:
            error_message = str(exc)

            if "429" not in error_message:
                raise

            if attempt == max_retries - 1:
                raise

            wait_time = 7 * (attempt + 1)

            print(
                f"Rate limit reached. "
                f"Retrying in {wait_time} seconds..."
            )

            time.sleep(wait_time)



def run_evaluation():
    results = []

    for case in TEST_CASES:
        start_time = time.perf_counter()

        try:
            parsed = parse_with_retry(case["query"])

            if hasattr(parsed, "model_dump"):
                parsed_data = parsed.model_dump()
            elif isinstance(parsed, dict):
                parsed_data = parsed
            else:
                parsed_data = vars(parsed)

            predicted_intent = parsed_data.get("intent", "unknown")

            status = "success"
            error = ""

        except Exception as exc:
            predicted_intent = "error"
            parsed_data = {}
            status = "error"
            error = str(exc)

        latency = time.perf_counter() - start_time

        results.append({
            "test_id": case["id"],
            "query": case["query"],
            "language": case["language"],
            "expected_intent": case["expected_intent"],
            "predicted_intent": predicted_intent,
            "correct": predicted_intent == case["expected_intent"],
            "latency_seconds": round(latency, 3),
            "status": status,
            "error": error,
            "parsed_output": json.dumps(
                parsed_data,
                ensure_ascii=False,
                default=str
            ),
        })

        print(
            f'{case["id"]}: Expected={case["expected_intent"]}, '
            f'Predicted={predicted_intent}, Status={status}'
        )

        if error:
            print(f"   Error: {error}")

    metrics = calculate_metrics(results)

    with open(
        OUTPUT_DIR / "evaluation_results.csv",
        "w",
        newline="",
        encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=results[0].keys()
        )
        writer.writeheader()
        writer.writerows(results)

    with open(
        OUTPUT_DIR / "metrics.json",
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(metrics, file, indent=4, ensure_ascii=False)

    print("\nEvaluation Summary")
    print(json.dumps(metrics, indent=4))

    return results, metrics


if __name__ == "__main__":
    run_evaluation()
