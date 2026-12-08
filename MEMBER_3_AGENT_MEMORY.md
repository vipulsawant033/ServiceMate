# Member 3 --- Custom ReAct Agent and Memory

**Branch:** `feature/agent-memory`\
**Owned area:** `agent/`, `memory/` and agent/memory tests.

## Your assignment

Build the orchestration layer that receives a resident message, uses the
NLP parser, chooses a registered backend tool, observes its result and
produces a grounded response. Implement safe conversation memory.

## Start-up procedure

1.  Confirm repository root; run `git status` and
    `git branch --show-current`.
2.  Read root `AGENTS.md`. Inspect `llm/`, `tools/`, `database/`,
    `app.py` and tests to understand actual interfaces.
3.  Coordinate function signatures and data schemas with Members 1
    and 2. Do not invent competing interfaces.
4.  Work only on `feature/agent-memory`; do not push to `main`.

## Required implementation

-   Implement a custom, transparent ReAct-style cycle: understand →
    decide → validate → act → observe → respond.
-   Use the NLP module to parse the request.
-   Select tools only from a fixed allowlist/registry.
-   Validate tool arguments before execution.
-   Pass trusted resident identity from the application context; do not
    trust a resident ID extracted from free text as authorization.
-   Ask clarification questions when required fields are missing.
-   Require explicit confirmation before booking or cancellation. Store
    pending action details and execute only after confirmation.
-   Do not claim success unless the backend tool returns success.
-   Handle tool errors, timeouts, unknown intents and malformed model
    output.
-   Keep agent orchestration independent of Streamlit.

## Memory requirements

-   Short-term memory: conversation turns, missing fields, pending
    confirmation and recent tool observations.
-   Long-term memory: only consent-based preferences useful across
    conversations.
-   Scope all memories to the authenticated resident.
-   Support retrieval, update and deletion.
-   Deleting a memory must remove it from the actual persistent store,
    not merely hide it in the prompt.
-   Do not store sensitive personal details unnecessarily.
-   Handle stale/conflicting preferences and allow the resident to
    correct them.
-   Keep memory retrieval separate from authorization; memory must never
    grant access to another resident's data.

## Suggested files

-   `agent/react_agent.py`
-   `agent/tool_registry.py` (coordinate registry ownership with Member
    2)
-   `agent/executor.py`
-   `memory/short_term.py`
-   `memory/long_term.py`
-   `memory/retriever.py`
-   `tests/test_agent.py`
-   `tests/test_memory.py`

Inspect first and adapt. Avoid duplicate registries or conflicting state
storage.

## Shared interface

Target entry point:

``` python
process_message(message: str, resident_id: str)
```

Return a structured response suitable for Streamlit, such as message,
status, pending_confirmation and optional data. Coordinate exact schema
with Member 4.

## Required tests

Test normal tool selection, missing fields, unknown tool rejection,
invalid arguments, backend failure, booking confirmation, cancellation
confirmation, confirmation rejection, resident isolation, memory
consent, retrieval, update and deletion.

## Commits

Make meaningful commits as work is completed, for example: 1.
`Add allowlisted tool registry` 2. `Implement ReAct execution cycle` 3.
`Add pending confirmation handling` 4.
`Implement short-term conversation state` 5.
`Add consent-based persistent memory` 6. `Add agent and memory tests`

Do not create artificial commits.

## Finish

Run relevant tests, inspect `git diff`, ensure no secrets or database
files are staged, then:

``` bash
git push -u origin feature/agent-memory
```

Report changed files, tests/results, commit hashes, interface
assumptions and integration notes. Do not merge to `main`.
