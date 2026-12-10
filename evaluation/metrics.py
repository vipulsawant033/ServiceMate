
def calculate_metrics(results):
    successful = [
        r for r in results if r["status"] == "success"
    ]

    total = len(results)
    failed = total - len(successful)

    if not successful:
        return {
            "total_test_cases": total,
            "successful_calls": 0,
            "failed_calls": failed,
            "intent_accuracy_percent": 0,
        }

    correct = sum(
        1 for r in successful
        if r["expected_intent"] == r["predicted_intent"]
    )

    language_metrics = {}

    for language in sorted(set(r["language"] for r in successful)):
        language_results = [
            r for r in successful if r["language"] == language
        ]

        language_correct = sum(
            1 for r in language_results
            if r["expected_intent"] == r["predicted_intent"]
        )

        language_metrics[language] = round(
            language_correct / len(language_results) * 100, 2
        )

    return {
        "total_test_cases": total,
        "successful_calls": len(successful),
        "failed_calls": failed,
        "correct_predictions": correct,
        "incorrect_predictions": len(successful) - correct,
        "intent_accuracy_percent": round(
            correct / len(successful) * 100, 2
        ),
        "average_latency_seconds": round(
            sum(r["latency_seconds"] for r in successful)
            / len(successful), 3
        ),
        "language_wise_accuracy": language_metrics,
    }
