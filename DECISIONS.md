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

## 8. Keep UI mostly unchanged

- Context: README says a nicer UI is nice to have, but the email emphasizes production hardening and proof.
- Options: Spend time redesigning UI; focus on backend correctness/evals.
- Choice: Prioritized runtime, eval, docs, and frontier.
- Trade-off: UI remains simple, but the high-signal engineering work is stronger.

## 9. Durable checkpointer deferred

- Context: The graph still uses `MemorySaver`.
- Options: Add SQLite/Postgres checkpointing now; document as production follow-up.
- Choice: Keep `MemorySaver` for demo simplicity and document the limitation.
- Trade-off: Current app is not multi-process durable; production deployment should replace the checkpointer.
