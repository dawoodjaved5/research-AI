# AI_LOG

## How I used AI

- Used AI to quickly map the repository and identify likely LangGraph failure points.
- Used AI to generate candidate fixes, then checked them against the actual code paths.
- Used AI to draft test/eval ideas, then narrowed them to deterministic cases that prove the README claims.
- Used AI to help structure documentation so the reasoning is explicit rather than buried in code.

## Where I overrode or constrained AI

- Did not pursue a broad UI redesign even though it was an easy visible improvement; the backend correctness risks were more important.
- Chose one frontier slice, cross-source agreement, instead of several shallow agent features.
- Avoided exact provider-specific token accounting because it would add complexity and reduce reproducibility.
- Kept the claim audit deterministic rather than adding another LLM call; I wanted the eval to be inspectable.
- Treated search failure as a safe failure instead of letting the synthesis agent answer from prior knowledge.

## Judgment calls under ambiguity

- The email asks for `AI_LOG.md`; `ASSIGNMENT.md` also mentions growth artifacts. I used `AI_LOG.md` as the explicit AI-collaboration artifact and added frontier/research docs because the full assignment asks for them.
- "Production-grade" can mean many things. I focused on the things most likely to hurt this app in real use: state, resume semantics, external API failure, budget, reproducibility, and untrusted content.
- I did not claim the system is fully production-ready; the remaining risks are documented in `BUGREPORT.md`, `RUN.md`, and `FRONTIER.md`.

## Honest self-assessment

- Solid: graph routing, interrupt/resume behavior, deterministic mock eval, budget guard, and safer search handling.
- Useful but partial: source agreement audit; it creates a visible groundedness signal but is not semantic entailment.
- Not production-complete: durable checkpoint storage, auth/rate-limits, full tracing, and provider-native cost accounting.

## What I would do with more time

- Add SQLite/Postgres checkpointing and deployment-ready config.
- Build a richer eval dataset with real-world company questions.
- Add indirect prompt-injection adversarial cases.
- Add source-level citations in final synthesis with URL-level provenance.
