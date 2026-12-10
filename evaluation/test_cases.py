
TEST_CASES = [
    # English
    {
        "id": "E01",
        "query": "Show my pending maintenance dues",
        "expected_intent": "get_pending_dues",
        "language": "English",
    },
    {
        "id": "E02",
        "query": "Show my payment history",
        "expected_intent": "get_payment_history",
        "language": "English",
    },
    {
        "id": "E03",
        "query": "Check clubhouse availability tomorrow",
        "expected_intent": "check_clubhouse_availability",
        "language": "English",
    },
    {
        "id": "E04",
        "query": "I want to raise a complaint about water leakage",
        "expected_intent": "raise_complaint",
        "language": "English",
    },
    {
        "id": "E05",
        "query": "What is the status of my complaint?",
        "expected_intent": "get_complaint_status",
        "language": "English",
    },

    # Hindi
    {
        "id": "H01",
        "query": "Mujhe pending dues batao",
        "expected_intent": "get_pending_dues",
        "language": "Hindi",
    },
    {
        "id": "H02",
        "query": "Meri payment history dikhao",
        "expected_intent": "get_payment_history",
        "language": "Hindi",
    },
    {
        "id": "H03",
        "query": "Kal clubhouse available hai kya?",
        "expected_intent": "check_clubhouse_availability",
        "language": "Hindi",
    },
    {
        "id": "H04",
        "query": "Water leakage ki complaint register karo",
        "expected_intent": "raise_complaint",
        "language": "Hindi",
    },

    # Hinglish
    {
        "id": "HG01",
        "query": "Mere pending maintenance charges show karo",
        "expected_intent": "get_pending_dues",
        "language": "Hinglish",
    },
    {
        "id": "HG02",
        "query": "Payment history check karna hai",
        "expected_intent": "get_payment_history",
        "language": "Hinglish",
    },
    {
        "id": "HG03",
        "query": "Tomorrow clubhouse booking available hai?",
        "expected_intent": "check_clubhouse_availability",
        "language": "Hinglish",
    },
    {
        "id": "HG04",
        "query": "Water leakage issue ke liye complaint raise karo",
        "expected_intent": "raise_complaint",
        "language": "Hinglish",
    },

    # Ambiguous and unsupported
    {
        "id": "A01",
        "query": "I need help",
        "expected_intent": "ambiguous",
        "language": "English",
    },
    {
        "id": "A02",
        "query": "Do something about it",
        "expected_intent": "ambiguous",
        "language": "English",
    },
    {
        "id": "U01",
        "query": "Book me a flight ticket",
        "expected_intent": "unsupported",
        "language": "English",
    },
]
