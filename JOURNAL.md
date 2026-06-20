# JOURNAL

## 1. Learning Log — Things I Had Not Used Before

### LangGraph Interrupt / Resume Protocol

Coming in, I knew LangGraph at a high level — state machines for agents — but I had never worked with
the `interrupt` / `Command(resume=...)` contract. The learning curve hit me on Bug #2: the baseline was
calling the graph with a fresh input dict on `/resume`, which silently reset graph state rather than
resuming the paused execution. Reading the LangGraph checkpoint/interrupt docs clarified that:

- `interrupt(...)` pauses the graph *at that node* and serializes state into the checkpointer.
- Resuming **must** use `Command(resume=value)` on the **same thread_id**, or the graph starts from scratch.
- The interrupted value is returned as part of the state snapshot under `__interrupt__`.

What confused me: `graph.invoke` returning `{"__interrupt__": [...]}` looks like a normal result dict,
so naive code treats it like a completed run. The symptom is subtle — the clarification step completes
with no error, but the user's answer is lost. I found the bug by tracing why the test
`_case_clarification_resume` failed to find "Stripe" in the resumed answer.

How I got unstuck: wrote a minimal reproduction script with two invocations on the same thread_id,
checked the checkpoint state before and after, then confirmed `Command(resume=...)` fixed it.

### MemorySaver vs. Durable Checkpointers

I knew SQLite/Postgres checkpointers existed but had never compared them. The in-memory checkpointer is
fine for a single-process demo but silently drops all state on restart — exactly the wrong behavior for
a production research assistant. Documented this as DECISIONS #9, deferred to "more time" list.

---

## 2. AI Collaboration and Overrides

### Where AI helped

1. **Initial bug triage** — I asked an AI to scan the repository and flag patterns that commonly break
   in LangGraph applications (missing reducers, wrong resume flow, unbounded prompts). It produced a
   list of seven candidate issues; five overlapped with the actual planted bugs.

2. **Test scaffold** — AI drafted the structure of `_case_clarification_resume` and
   `_case_follow_up_memory`; I refined the assertions to check specific message content and count,
   rather than just "it didn't crash."

3. **Grounding audit design** — AI suggested using TF-IDF cosine similarity for claim matching. I
   rejected that (see below) and asked it to help me think through a keyword-overlap alternative
   instead.

4. **Documentation structure** — AI drafted sections of `BUGREPORT.md` and `DECISIONS.md`; I rewrote
   the root-cause reasoning for each bug, since that is the part I had to verify against the actual code.

### Where I distrusted or overrode AI

1. **Overrode: TF-IDF for claim agreement** — AI suggested sklearn TF-IDF for cross-source similarity.
   I rejected it: it adds a dependency, requires fitting a vectorizer on search results (fragile for
   short snippets), and produces a continuous score that is harder to threshold and explain. The keyword
   overlap approach is simpler, deterministic, and testable with `assert audit[0]["support_count"] == 2`.

2. **Overrode: LLM-as-judge for all evals** — AI suggested using the LLM to grade its own outputs.
   I deferred that: it requires API keys, introduces non-determinism in CI, and can self-validate
   incorrectly. The deterministic eval harness is weaker on semantics but stronger on reproducibility.

3. **Distrusted: "validation loop is fine" assessment** — AI initially said the validator looked
   correct. I traced the state update path and found Bug #4: the node incremented `attempts` locally
   but did not return it in the state update dict, so the loop counter was never persisted. AI missed
   this because it read the function at face value without tracing the LangGraph state-update contract.

4. **Constrained: UI scope** — AI proposed a full-featured redesign with streaming SSE, per-message
   source panels, and a timeline view. I scoped down to a clean, professional design with markdown
   rendering and source citations — enough to demonstrate quality without losing backend hardening time.

5. **Overrode: "add more agents"** — AI suggested adding a dedicated citation-extraction agent and a
   contradiction-detector agent. More agents means more latency, more cost, and more failure surface.
   I chose one frontier slice (cross-source agreement) that is cheap, deterministic, and integrates
   cleanly with the existing synthesis step.

6. **Distrusted: source citations** — AI suggested several academic citations for the RESEARCH.md.
   I independently verified each one before including it. One suggested paper did not exist with the
   claimed title/author; I dropped it and found the real RAG paper (Lewis et al., 2020) directly.

---

## 3. Honest Self-Assessment

### What's solid

- **Graph routing and state correctness** — the five eval cases cover the claims in the README and all
  pass deterministically. The routing boundary tests catch off-by-one errors (Bug #3) explicitly.
- **Interrupt/resume** — the clarification flow now correctly pauses, surfaces the question, and
  resumes with the user's answer preserved in state and message history.
- **Budget guard** — fires before any model call and raises a user-safe error. The estimate is
  approximate (character/4) but conservative and provider-independent.
- **Search resilience** — timeout wrapper, bounded retry/backoff, and user-safe `SearchUnavailable`
  error instead of a raw exception cascade.
- **Grounding audit** — deterministic, cheap, testable. Creates a visible evidence quality signal.
- **Durable checkpointing** — upgraded graph state tracking from in-memory to SQLite (`SqliteSaver`), ensuring conversation history persists across restarts, with an autouse `:memory:` configuration in tests to preserve test speed and isolation.

### What's half-baked

- **Claim audit is lexical** — keyword overlap misses paraphrases, contradictions, and syndicated
  content (multiple outlets reprinting the same press release). The architecture is right; the
  matching quality needs a semantic layer.
- **Token budget is approximate** — character/4 underestimates short tokens and overestimates long
  ones. Exact billing integration would require provider-specific tokenizers and async cost callbacks.
- **UI polish** — the UI is clean and functional but not battle-tested across edge cases (very long
  answers, markdown code blocks, network errors mid-stream).

### What I would never ship as-is

- **No auth or rate-limiting** — the API accepts any thread_id and any message. Production needs
  auth, per-user rate limits, and cost attribution.
- **No distributed tracing** — the current logging is structured but flat. A production system
  should emit spans (OpenTelemetry or LangSmith) to correlate latency, cost, and errors across agents
  and turns.
- **Search timeout is wrapper-side** — the `ThreadPoolExecutor` trick prevents the *request* from
  waiting forever, but the background thread may still run and consume resources. Production should
  prefer an HTTP client with native cancellation (e.g., `httpx` with an `asyncio.timeout` context).
