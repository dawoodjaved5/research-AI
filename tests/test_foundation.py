"""Regression tests for defects found in the baseline."""

import pytest
from langchain_core.messages import HumanMessage

from app.budget import BudgetExceeded, enforce_budget
from app.graph import route_after_research, route_after_validation
from app.grounding import build_claim_audit
from app.tools.search import sanitize_results


def test_confidence_threshold_is_inclusive():
    assert route_after_research({"confidence_score": 6}) == "synthesis"


def test_validation_stops_at_max_attempts():
    assert route_after_validation({"validation_result": "insufficient", "attempts": 3}) == "synthesis"


def test_budget_guard_rejects_large_prompts(monkeypatch):
    monkeypatch.setattr("app.budget.settings.max_total_tokens", 1000)
    with pytest.raises(BudgetExceeded):
        enforce_budget(label="test", messages=[HumanMessage(content="x" * 8000)], expected_output_tokens=200)


def test_search_results_are_sanitized():
    results = sanitize_results([{"title": "  A\nB  ", "url": "https://x.test", "content": "hello\x00world"}])
    assert results == [{"title": "A B", "url": "https://x.test", "content": "hello world"}]


def test_claim_audit_detects_cross_source_support():
    audit = build_claim_audit(
        [
            {"url": "mock://a", "content": "Acme expanded payments infrastructure for enterprise customers in 2025."},
            {"url": "mock://b", "content": "Acme expanded payments infrastructure for large enterprise customers this year."},
        ]
    )
    assert audit[0]["support_count"] == 2
