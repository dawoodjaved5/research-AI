# FRONTIER

## Feature: Cross-source claim agreement audit

The frontier slice adds a deterministic claim audit between retrieval and synthesis. Search results are split into candidate claims, compared across source URLs, and labeled as:

- `supported_by_multiple_sources`
- `single_source_only`

The synthesis agent receives this audit and is instructed to distinguish stronger claims from weaker single-source claims.

## Why this is non-obvious

The obvious feature would be "add another validator agent" or "make the UI nicer." I chose a smaller but more defensible intervention: make the evidence structure visible before the final answer. This changes the assistant from "summarize whatever search returned" toward "show how strongly the retrieved evidence agrees."

## Working slice

- `app/grounding.py:38` builds the claim audit.
- `app/agents/research.py:84` computes the audit from search results.
- `app/agents/synthesis.py:20` uses the audit during final answer generation.
- `app/eval.py:86` verifies cross-source support detection.

## Design rationale

- Deterministic: the audit can run in mock mode and be regression-tested.
- Cheap: it avoids an extra model call.
- Transparent: reviewers can inspect exactly which URLs support each claim.
- Conservative: single-source claims are not discarded, but they are labeled weaker.

## Roads not taken

1. Multi-agent debate validator
   - Rejected because it adds cost and can create the appearance of rigor without better evidence.
2. Long-term research memory/cache
   - Rejected because cache invalidation and freshness are hard for company research, where recent facts matter.
3. Full semantic entailment model
   - Rejected for the timebox; it would improve paraphrase handling but adds another dependency and evaluation burden.

## Hardest stretch

The hardest part was making the frontier useful without making the system brittle. A lexical agreement audit is imperfect, but it gives a concrete, testable groundedness signal and a place to attach future semantic entailment.

## What I would build next

- Add contradiction labels, not just support labels.
- Extract final answer citations from the audit rather than listing sources separately.
- Add adversarial search snippets to test indirect prompt injection.
- Use a lightweight NLI/entailment model or LLM judge as an optional second-pass evaluator.
