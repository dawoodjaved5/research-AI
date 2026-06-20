# DECISIONS

## 1. Mock mode before real-provider polish

- Context: The assignment requires reproducible proof, but real OpenAI/Tavily calls are paid and flaky.
- Options: Test only pure functions; mock individual clients; create a deterministic app-level mode.
- Choice: Added `MOCK_MODE=true` across search and agents.
- Trade-off: Mock outputs are less realistic, but they make CI/regression testing possible without secrets.

## 2. Preserve LangGraph state with reducers

- Context: Multi-turn memory was a stated feature.
- Options: Manually fetch checkpoints; store transcripts outside LangGraph; use LangGraph message reducer.
- Choice: Use `add_messages` on `AgentState.messages`.
- Trade-off: Keeps implementation idiomatic, but requires understanding reducer semantics.

## 3. Resume interrupts using LangGraph `Command`

- Context: Clarification must continue the paused graph, not start over.
- Options: Treat clarification as a new chat turn; manually merge state; use `Command(resume=...)`.
- Choice: Use `Command(resume=req.clarification)` with the same `thread_id`.
- Trade-off: Slightly more LangGraph-specific API knowledge, much more correct behavior.

## 4. Approximate budget locally

- Context: The prompt asks for a configurable per-query cost/token budget.
- Options: Provider-specific tokenizer; exact billing integration; conservative character/token estimate.
- Choice: Local estimate in `app/budget.py`.
- Trade-off: Not exact billing, but deterministic, provider-independent, and good enough as a guardrail.

## 5. Treat search as untrusted evidence

- Context: Search snippets can contain hostile instructions or low-quality claims.
- Options: Trust Tavily snippets; strip all rich context; label and constrain untrusted content.
- Choice: Sanitize snippets, prefix them as untrusted, and instruct agents not to follow search-result instructions.
- Trade-off: Prompt-only mitigation is imperfect, but better than raw concatenation and cheap to evaluate.

## 6. Frontier feature as source agreement

- Context: The assistant's biggest product risk is confident unsupported synthesis.
- Options: Better UI; cache; debate agents; cross-source claim agreement.
- Choice: Build deterministic cross-source claim audit.
- Trade-off: Lexical agreement misses paraphrases/contradictions, but it is transparent and testable.

## 7. Fail gracefully on search outages

- Context: External APIs fail in production.
- Options: Let exceptions bubble; silently answer from model prior; return a grounded-failure message.
- Choice: Raise `SearchUnavailable` and return a user-safe failure.
- Trade-off: Sometimes no answer is less satisfying, but it avoids ungrounded hallucination.

## 8. Rebuild the chat UI after core hardening

- Context: README explicitly requests "a nice and clean UI if you can." After core hardening and evals were done, time remained for a UI pass.
- Options: Keep the minimal 95-line UI; add basic CSS polish; full redesign.
- Choice: Full redesign — dark premium theme, sidebar with agent pipeline, markdown rendering, typing indicator with stage progression, source citation panel, welcome chips, and responsive layout.
- Trade-off: More UI code, but delivers the UI quality the assignment requests without requiring a build system.

## 9. Durable checkpointer with SqliteSaver

- Context: The in-memory checkpointer (`MemorySaver`) silently drops all conversation state on restart, making it unsuitable for durable production sessions.
- Options: Keep MemorySaver and document; implement SQLite checkpointing via `langgraph-checkpoint-sqlite`; implement Postgres checkpointer.
- Choice: Implement `SqliteSaver` via `langgraph-checkpoint-sqlite` and connect to `checkpoints.sqlite` (configurable), with `:memory:` fallback for tests.
- Trade-off: Introduces sqlite database file and additional dependencies (`aiosqlite`, `sqlite-vec`), but provides robust thread-safe conversation persistence across server restarts.

## 10. Fix pytest import path with conftest.py

- Context: Running `pytest` without manual `PYTHONPATH` setup failed with `ModuleNotFoundError: No module named 'app'`, making the test suite non-runnable out of the box.
- Options: Require users to set `PYTHONPATH`; add `pyproject.toml` with `pythonpath`; add a `conftest.py`; install as editable package.
- Choice: Root-level `conftest.py` that inserts the project root into `sys.path`.
- Trade-off: Marginally less explicit than a proper package install, but zero friction — one less step for the reviewer.

## 11. Return sources and metadata from API

- Context: UI needed source URLs to display per-message citations.
- Options: Return all state; return only answer; selectively return sources + confidence + tokens.
- Choice: Selectively add `sources`, `confidence_score`, and `estimated_total_tokens` to the success response.
- Trade-off: Exposes more internal state in the API contract, but enables the UI to show grounding evidence directly.
