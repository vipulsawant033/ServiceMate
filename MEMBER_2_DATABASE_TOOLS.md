# Member 2 --- SQLite Database and Backend Tools

**Branch:** `feature/database-tools`\
**Owned area:** `database/`, `tools/` and backend-specific tests.

## Your assignment

Implement reliable SQLite data access and the backend functions used by
ServiceMate. The application needs clubhouse booking, complaint
management, resident dues and payment history.

## Start-up procedure

1.  Confirm repository root; run `git status` and
    `git branch --show-current`.
2.  Read root `AGENTS.md`. Inspect `database/schema.sql`,
    `database/db.py`, `database/seed.py`, `database/test_db.py`,
    `tools/`, `requirements.txt` and current tests.
3.  Preserve working schema and seed data unless a migration/change is
    necessary. Explain schema changes.
4.  Work only on `feature/database-tools`, never directly on `main`.

## Required implementation

Implement or improve these backend operations: -
`check_clubhouse_availability` - `book_clubhouse` -
`cancel_clubhouse_booking` - `get_booking_details` - `raise_complaint` -
`get_complaint_status` - `get_pending_dues` - `get_payment_history` -
`get_resident_details`

Use separate modules where sensible: - `tools/booking_tools.py` -
`tools/complaint_tools.py` - `tools/payment_tools.py` -
`tools/resident_tools.py`

## Data and security requirements

-   Use parameterized SQL only.
-   Validate all arguments and dates/times.
-   Enforce foreign keys.
-   Prevent overlapping clubhouse bookings, including concurrent
    attempts as far as SQLite transaction handling allows.
-   Check resident ownership for every resident-specific read/write.
-   Never let a caller supply another resident ID and thereby access
    their private data without authorization. The trusted resident
    identity should come from the application/agent context.
-   Booking and cancellation should be confirmed by the user before
    execution; backend functions must not silently bypass the
    confirmation workflow.
-   Generate unique booking/complaint identifiers safely.
-   Return predictable structured results and useful errors.
-   Use synthetic data only. Never commit a live `.db` file or real
    resident details.

## Shared interface

Target tool contract:

``` python
execute_tool(tool_name: str, arguments: dict, resident_id: str) -> dict
```

If a registry is assigned to Member 3, expose callable functions and
coordinate the registry integration rather than duplicating it. A result
should consistently include success, message, data and error fields (or
the existing agreed equivalent).

## Required tests

Test: - available and unavailable booking slots; - overlapping booking
prevention; - invalid dates/times; - unknown resident; - successful and
unsuccessful cancellation; - complaint creation and status retrieval; -
pending dues and payment history; - attempts to access another
resident's data; - database failure handling.

## Commits

Make meaningful milestone commits, for example: 1.
`Harden SQLite schema and connection handling` 2.
`Implement clubhouse booking operations` 3.
`Implement complaint management tools` 4.
`Implement payment and resident tools` 5.
`Add backend validation and unit tests`

Only commit work actually completed.

## Finish

Run relevant tests and inspect `git diff`. Ensure `.env`, `*.db` and
secrets are not staged. Then:

``` bash
git push -u origin feature/database-tools
```

Report changed files, tests/results, commit hashes, any schema changes
and integration notes. Do not merge to `main`.
