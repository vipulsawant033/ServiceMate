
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

# Paired meanings provide a controlled English/Hinglish comparison.
# Dates are interpreted against 2027-01-01 by the evaluation runner.
PAIRS = [
    ("Show my dues", "Mere dues dikhao", "get_pending_dues", {}, "standard"),
    ("Show my payment history", "Meri payment history dikhao", "get_payment_history", {}, "standard"),
    ("Show booking CB1001", "Booking CB1001 dikhao", "get_booking_details", {"booking_id": "CB1001"}, "standard"),
    ("Cancel booking CB1001", "Booking CB1001 cancel karo", "cancel_clubhouse_booking", {"booking_id": "CB1001"}, "standard"),
    ("Show complaint CMP1001 status", "Complaint CMP1001 ka status batao", "get_complaint_status", {"complaint_id": "CMP1001"}, "standard"),
    ("Is the clubhouse available tomorrow?", "Kal clubhouse available hai kya?", "check_clubhouse_availability",
     {"booking_date": "2027-01-02"}, "standard"),
    ("Is the clubhouse free tomorrow evening?", "Kal evening mein clubhouse free hai kya?", "check_clubhouse_availability",
     {"booking_date": "2027-01-02", "time_of_day": "evening"}, "missing_details"),
    ("Book clubhouse tomorrow from 4 pm to 6 pm", "Kal 4 pm se 6 pm clubhouse book karo", "book_clubhouse",
     {"booking_date": "2027-01-02", "start_time": "16:00", "end_time": "18:00"}, "standard"),
    ("Book the clubhouse", "Clubhouse book karna hai", "book_clubhouse", {}, "missing_details"),
    ("Cancel my booking", "Meri booking cancel karo", "cancel_clubhouse_booking", {}, "missing_details"),
    ("What is my complaint status?", "Meri complaint ka status kya hai?", "get_complaint_status", {}, "missing_details"),
    ("Show my dues and payment history", "Mere dues aur payment history dikhao", "ambiguous", {}, "multiple_requests"),
    ("Book a slot and raise a complaint", "Slot book karo aur complaint raise karo", "ambiguous", {}, "multiple_requests"),
    ("I need help", "Mujhe help chahiye", "ambiguous", {}, "ambiguous"),
    ("Book a flight ticket", "Flight ticket book karo", "unsupported", {}, "unsupported"),
    ("What do you remember about me?", "Mere baare mein kya yaad hai?", "recall_memory", {}, "memory"),
]

for index, (english, hinglish, intent, entities, category) in enumerate(PAIRS, start=1):
    for language, query in (("English", english), ("Hinglish", hinglish)):
        TEST_CASES.append({
            "id": f"P{index:02d}-{language}", "pair_id": f"P{index:02d}",
            "query": query, "language": language, "expected_intent": intent,
            "expected_entities": entities, "category": category,
        })
