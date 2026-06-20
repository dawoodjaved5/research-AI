# EVAL

## Goal

The evaluation harness catches regressions in the assistant claims that matter most: routing, memory, human-in-the-loop resume, budget protection, and groundedness support.

## Command

```bash
MOCK_MODE=true python -m app.eval
```

This command is deterministic and does not require OpenAI or Tavily keys.

## Current result

```json
{
  "passed": 5,
  "failed": 0
}
```

Measured locally on 2026-06-20 with Python 3.13.11. Full output includes per-case latency.

## Labeled cases

| Case | Label | What it catches |
|---|---|---|
| `routing_boundaries` | pass/fail | Confidence score equal to threshold routes to synthesis; validation stops at max attempts. |
| `clarification_resume` | pass/fail | Ambiguous prompt interrupts, then resumes with `Command(resume=...)` and preserves clarification. |
| `follow_up_memory` | pass/fail | A second turn appends to the existing message history instead of replacing it. |
| `budget_guard` | pass/fail | Oversized prompt is rejected before model invocation. |
| `claim_audit` | pass/fail | Similar claims across separate sources are marked as multi-source support. |

## Metrics tracked

- `passed` / `failed`: regression gate.
- `latency_ms`: lightweight latency budget signal per case.
- Budget estimate: `estimated_input_tokens` and `estimated_total_tokens` are stored in graph state by guarded nodes.
- Groundedness proxy: number of claims labeled `supported_by_multiple_sources` vs `single_source_only`.

## Why these tests

The baseline claims multi-turn memory, human-in-the-loop clarification, confidence routing, validation loops, and production readiness. The harness targets those claims directly instead of only testing that the graph compiles.

## What I would add with more time

- A larger YAML/JSONL eval dataset with expected route traces.
- LLM-as-judge groundedness scoring against cited source snippets.
- Prompt-injection fixtures embedded in mock search results.
- Real Tavily smoke eval marked optional and skipped without keys.
- Cost dashboards over many runs rather than one-run projected token checks.
