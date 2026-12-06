# ServiceMate --- Shared Coding-Agent Instructions

## Project overview

ServiceMate is a Python-based conversational AI helpdesk for an
apartment society. Residents can check/book/cancel clubhouse
reservations, raise and track maintenance complaints, and check
maintenance dues/payment history. It must support English, Hindi and
Hinglish.

## Technology

-   Python
-   Streamlit
-   SQLite
-   API-accessible LLM
-   Pydantic
-   Custom Python ReAct loop
-   Pytest

## Repository structure

Follow the existing repository structure. Expected modules include: -
`llm/` --- language model client, prompts, intent extraction and
schemas - `database/` --- SQLite schema, connection and seed data -
`tools/` --- validated backend operations - `agent/` --- ReAct
orchestration and tool registry - `memory/` --- short-term state and
consent-based long-term preferences - `evaluation/` --- test cases,
metrics and experiment outputs - `tests/` --- automated tests - `app.py`
--- Streamlit entry point

Do not create duplicate modules if equivalent files already exist.
Inspect the repository before editing.

## Mandatory rules for every coding agent

1.  Start by inspecting the repository, current branch, recent commits
    and existing interfaces.
2.  Work only within the assigned member's branch and responsibility.
3.  Do not push or commit directly to `main`.
4.  Do not overwrite working code or delete files without explaining
    why.
5.  Avoid editing another member's owned files. If an integration change
    is essential, document it and keep it minimal.
6.  Use modular, typed, readable Python. Add docstrings for public
    functions.
7.  Validate external/model-generated inputs with Pydantic or explicit
    validation.
8.  Use parameterized SQL. Never execute model-generated SQL or
    arbitrary Python.
9.  Keep API keys in environment variables. Never commit `.env`,
    credentials, tokens, real resident data, database files or secrets.
10. Use synthetic resident records only.
11. Add tests for new functionality and run relevant tests before
    reporting completion.
12. Do not fabricate test results, metrics, commits or implementation
    status.
13. Make meaningful commits at real milestones; do not create empty or
    artificial commits.
14. Update documentation when interfaces, setup or behaviour changes.
15. If a dependency or API key is unavailable, implement a clean
    configuration/error path and clearly report what could not be
    tested.

## Shared interface contracts

Treat these as the target contracts. Before implementing, inspect
whether the repository already has equivalent signatures. If it does,
preserve the existing interface or propose a coordinated change rather
than silently creating a competing one.

-   NLP: `parse_intent(message, context=None) -> structured intent`
-   Agent:
    `process_message(message, resident_id) -> structured response`
-   Tool registry:
    `execute_tool(tool_name, arguments, resident_id) -> structured result`
-   Database: `get_connection()`
-   Memory: `retrieve_memory(resident_id, query=None)`

Structured intent should represent at least: - `intent` - `language` -
`entities` - `missing_fields` - `confidence` (when available) -
`requires_confirmation` (when relevant)

Tool results should use a consistent structure, for example: -
`success: bool` - `message: str` - `data: dict | list | None` -
`error: str | None`

Do not assume these exact field names are already implemented.
Coordinate any schema changes across the team.

## Functional and safety requirements

-   Validate resident identity before accessing resident-specific
    information.
-   Never disclose one resident's bookings, complaints, payments or
    memories to another resident.
-   Check clubhouse availability before booking and prevent overlapping
    reservations.
-   Ask for confirmation before booking or cancelling.
-   Do not claim an operation succeeded unless the backend confirms it.
-   Use an allowlist of registered tools; never call arbitrary
    functions.
-   Long-term memory must be consent-based, resident-scoped, editable
    and deletable.
-   Keep short-term conversation state separate from long-term
    preferences.
-   Ask a clarification question when required fields are missing or
    ambiguous.
-   Support English, Hindi and Hinglish without assuming every message
    is monolingual.

## Git workflow

Each member should: 1. Fetch/pull the latest `main` before starting. 2.
Create/use only their assigned feature branch. 3. Commit logical,
completed increments with descriptive messages. 4. Push only their own
feature branch. 5. Open a Pull Request targeting `main`. 6. Resolve
review feedback and update the same branch.

Example:

``` bash
git checkout main
git pull origin main
git checkout -b feature/your-assigned-branch
# implement and test
git status
git add path/to/changed/files
git commit -m "Add validated intent extraction"
git push -u origin feature/your-assigned-branch
```

For later updates:

``` bash
git add path/to/changed/files
git commit -m "Add multilingual intent tests"
git push
```

Never use `git add .` blindly if it could include `.env`, databases,
generated files or another member's work. Inspect `git status` first.

## Definition of done

A task is complete only when: - the implementation exists in the
assigned module; - inputs and errors are handled; - relevant automated
tests have been added and run; - documentation is updated; - no secrets
or generated database files are committed; - changes are committed and
pushed to the assigned branch; - the agent reports files changed,
commands run, actual test outcomes, commit hashes and remaining
limitations.

## Instructions to the coding agent

Do not attempt to build the entire application. Implement only the
member-specific assignment supplied in the member prompt. First provide
a short implementation plan, then make changes, run tests, and summarize
the result. Ask before making a breaking interface change.
