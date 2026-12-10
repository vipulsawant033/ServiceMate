
"""ServiceMate - Streamlit interface for the apartment society helpdesk."""

import sqlite3

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from agent.react_agent import process_message
from database.resident_repository import list_residents
from memory.short_term import get_state


# ---------------------------------------------------------
# Page configuration
# ---------------------------------------------------------

st.set_page_config(
    page_title="ServiceMate",
    page_icon="🏢",
    layout="centered",
)

st.title("🏢 ServiceMate")
st.caption("Your apartment society helpdesk assistant")
st.divider()


# ---------------------------------------------------------
# Resident management
# ---------------------------------------------------------

@st.cache_data(ttl=30)
def get_residents():
    """Fetch residents through the database repository."""
    try:
        return list_residents()
    except sqlite3.Error:
        return []


def load_conversation(resident_id):
    """Load saved conversation history for a resident."""

    state = get_state(resident_id)
    turns = state.get("turns", [])

    return [
        {
            "role": turn["role"],
            "content": turn["content"],
        }
        for turn in turns
        if turn.get("role") in {"user", "assistant"}
    ]


# ---------------------------------------------------------
# Structured response display
# ---------------------------------------------------------

def display_response_data(data):
    """Display structured backend results in a readable format."""

    if data is None:
        return

    if isinstance(data, list):

        if not data:
            st.info("No records found.")
            return

        if all(isinstance(item, dict) for item in data):
            st.dataframe(
                data,
                use_container_width=True,
                hide_index=True,
            )

            # Highlight payment information when available.
            for item in data:
                if "amount" in item:
                    st.metric(
                        label=f"Amount - {item.get('payment_id', 'Payment')}",
                        value=f"₹{item['amount']:,.2f}",
                    )

                if item.get("booking_id"):
                    st.caption(
                        f"Booking ID: {item['booking_id']}"
                    )

                if item.get("complaint_id"):
                    st.caption(
                        f"Complaint ID: {item['complaint_id']}"
                    )

        else:
            for item in data:
                st.write(item)

    elif isinstance(data, dict):

        if "booked_slots" in data:
            st.write(f"**Booking date:** {data['booking_date']}")
            if data["booked_slots"]:
                st.dataframe(data["booked_slots"], hide_index=True)
            else:
                st.info("There are no confirmed bookings for this date.")
            if data.get("requested_time_of_day"):
                st.info("Please provide start and end times to check a specific slot.")
            return

        important_fields = [
            "booking_id",
            "complaint_id",
            "payment_id",
            "amount",
            "booking_date",
            "start_time",
            "end_time",
            "due_date",
            "payment_status",
            "status",
            "category",
            "description",
        ]

        displayed = False

        for field in important_fields:
            if field in data and data[field] is not None:
                value = data[field]

                if field == "amount":
                    value = f"₹{float(value):,.2f}"

                st.write(
                    f"**{field.replace('_', ' ').title()}:** {value}"
                )

                displayed = True

        if not displayed:
            st.json(data)

    else:
        st.write(data)


def display_message(message):
    """Render an individual chat message and its structured data."""

    with st.chat_message(message["role"]):

        st.markdown(message["content"])

        status = message.get("status")

        if status == "error":
            st.error(
                "The requested operation could not be completed."
            )

        elif status == "success":
            st.caption("Operation completed successfully.")

        elif status == "pending_confirmation":
            st.warning("Waiting for your confirmation.")

        elif status == "needs_clarification":
            st.info("Additional information is required.")

        elif status == "cancelled":
            st.info("The pending action was cancelled.")

        data = message.get("data")

        if data is not None:
            with st.expander(
                "View detailed information",
                expanded=True,
            ):
                display_response_data(data)


# ---------------------------------------------------------
# Sidebar - Resident selector
# ---------------------------------------------------------

with st.sidebar:

    st.header("👤 Resident profile")

    residents = get_residents()

    if not residents:
        st.error(
            "No residents found. Please initialize and seed the database."
        )
        st.stop()

    resident_options = {
        f'{resident["name"]} ({resident["flat_number"]})':
        resident["resident_id"]
        for resident in residents
    }

    selected_label = st.selectbox(
        "Select demo resident",
        options=list(resident_options.keys()),
    )

    resident_id = resident_options[selected_label]

    st.caption(f"Resident ID: {resident_id}")
    st.caption(
        "Academic demo only — not production authentication."
    )

    st.divider()

    st.subheader("💡 What I can help with")

    st.markdown(
        """
        - 🏊 Clubhouse availability
        - 📅 Clubhouse bookings
        - ❌ Booking cancellations
        - 🛠️ Maintenance complaints
        - 📋 Complaint status
        - 💳 Pending maintenance dues
        - 📄 Payment history
        """
    )

    st.divider()

    st.caption("🌐 Supports English, Hindi and Hinglish.")


# ---------------------------------------------------------
# Initialize conversation session
# ---------------------------------------------------------

if st.session_state.get("active_resident_id") != resident_id:

    st.session_state.active_resident_id = resident_id

    st.session_state.messages = load_conversation(resident_id)


if "messages" not in st.session_state:
    st.session_state.messages = []


# ---------------------------------------------------------
# Welcome message
# ---------------------------------------------------------

if not st.session_state.messages:

    st.info(
        f"Welcome, {selected_label.split(' (')[0]}! "
        "How can I help you today?"
    )

    st.markdown("**Try asking:**")

    quick_actions = [
        "Show my pending maintenance dues",
        "Show my payment history",
        "Check clubhouse availability tomorrow",
        "I want to raise a maintenance complaint",
    ]

    for action in quick_actions:

        if st.button(action, use_container_width=True):
            st.session_state.pending_prompt = action
            st.rerun()


# ---------------------------------------------------------
# Display conversation history
# ---------------------------------------------------------

for message in st.session_state.messages:
    display_message(message)


# ---------------------------------------------------------
# Chat input
# ---------------------------------------------------------

user_message = st.chat_input(
    "Ask ServiceMate something in English, Hindi or Hinglish..."
)

# Support quick-action buttons.
if st.session_state.get("pending_prompt"):
    user_message = st.session_state.pop("pending_prompt")


if user_message and user_message.strip():

    user_message = user_message.strip()

    # Display and store user message.
    st.session_state.messages.append(
        {
            "role": "user",
            "content": user_message,
        }
    )

    try:

        with st.spinner(
            "🤖 ServiceMate is processing your request..."
        ):

            response = process_message(
                user_message,
                resident_id,
            )

        if not isinstance(response, dict):
            raise ValueError(
                "Invalid response received from the agent."
            )

        assistant_message = response.get(
            "message",
            "Sorry, I could not process your request.",
        )

        if response.get("reset_history"):
            st.session_state.messages = []

        # Store the complete response for UI rendering.
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": assistant_message,
                "status": response.get("status"),
                "data": response.get("data"),
                "pending_confirmation": response.get(
                    "pending_confirmation",
                    False,
                ),
            }
        )

    except Exception as error:

        # Do not expose internal exceptions or secrets to residents.
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": (
                    "Sorry, ServiceMate is temporarily unavailable. "
                    "Please try again later."
                ),
                "status": "error",
            }
        )

        # Keep technical details in the developer terminal.
        print(
            f"ServiceMate UI integration error: "
            f"{type(error).__name__}: {error}"
        )

    st.rerun()


# ---------------------------------------------------------
# Footer
# ---------------------------------------------------------

st.divider()

st.caption(
    "ServiceMate | Apartment Society Helpdesk | "
    "Academic Conversational AI Project"
)
