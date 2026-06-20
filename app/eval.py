"""Deterministic evaluation harness.

Run with:
    MOCK_MODE=true python -m app.eval
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from time import perf_counter

from langchain_core.messages import HumanMessage
from langgraph.types import Command

from app.budget import BudgetExceeded, enforce_budget
from app.config import settings
from app.graph import graph, route_after_research, route_after_validation
from app.grounding import build_claim_audit


@dataclass
class EvalResult:
    name: str
    passed: bool
    details: str
    latency_ms: int


def _run_case(name: str, func) -> EvalResult:
    started = perf_counter()
    try:
        details = func()
        return EvalResult(name, True, details, int((perf_counter() - started) * 1000))
    except AssertionError as exc:
        return EvalResult(name, False, str(exc), int((perf_counter() - started) * 1000))
    except Exception as exc:
        return EvalResult(name, False, f"{exc.__class__.__name__}: {exc}", int((perf_counter() - started) * 1000))


def _case_routing_boundaries() -> str:
    settings.confidence_threshold = 6
    assert route_after_research({"confidence_score": 6}) == "synthesis"
    assert route_after_research({"confidence_score": 5}) == "validator"
    assert route_after_validation({"validation_result": "insufficient", "attempts": 2}) == "research"
    settings.max_validation_attempts = 3
    assert route_after_validation({"validation_result": "insufficient", "attempts": 3}) == "synthesis"
    return "threshold equality and validation max-attempt boundary passed"


def _case_clarification_resume() -> str:
    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    first = graph.invoke({"messages": [HumanMessage(content="Tell me about the company")], "attempts": 0}, config)
    assert "__interrupt__" in first, "ambiguous request did not interrupt"
    resumed = graph.invoke(Command(resume="Stripe"), config)
    assert resumed["messages"][-1].content, "resume did not produce an answer"
    assert "Stripe" in resumed["messages"][-1].content, "clarification was not preserved in answer"
    return "ambiguous query interrupted and resumed with clarification"


def _case_follow_up_memory() -> str:
    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    first = graph.invoke({"messages": [HumanMessage(content="Research Stripe recent developments")], "attempts": 0}, config)
    second = graph.invoke({"messages": [HumanMessage(content="What about competitive pressure?")], "attempts": 0}, config)
    assert len(second["messages"]) > len(first["messages"]), "conversation history did not accumulate"
    return f"history accumulated to {len(second['messages'])} messages"


def _case_budget_guard() -> str:
    original_max = settings.max_total_tokens
    settings.max_total_tokens = 1000
    try:
        try:
            enforce_budget(label="eval-budget", prompt_text="x" * 8000, expected_output_tokens=200)
        except BudgetExceeded:
            return "oversized prompt rejected"
        raise AssertionError("budget guard did not reject oversized prompt")
    finally:
        settings.max_total_tokens = original_max


def _case_claim_audit() -> str:
    audit = build_claim_audit(
        [
            {
                "url": "mock://a",
                "content": "Stripe expanded payments infrastructure for enterprise customers in 2025.",
            },
            {
                "url": "mock://b",
                "content": "Analysts noted Stripe expanded payments infrastructure for larger enterprise customers.",
            },
        ]
    )
    assert audit, "claim audit was empty"
    assert audit[0]["support_count"] >= 2, "cross-source support was not detected"
    return "cross-source support detected"


def main() -> int:
    settings.mock_mode = True
    settings.search_max_retries = 0

    cases = [
        ("routing_boundaries", _case_routing_boundaries),
        ("clarification_resume", _case_clarification_resume),
        ("follow_up_memory", _case_follow_up_memory),
        ("budget_guard", _case_budget_guard),
        ("claim_audit", _case_claim_audit),
    ]
    results = [_run_case(name, func) for name, func in cases]
    payload = {
        "passed": sum(result.passed for result in results),
        "failed": sum(not result.passed for result in results),
        "results": [result.__dict__ for result in results],
    }
    print(json.dumps(payload, indent=2))
    return 0 if payload["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
