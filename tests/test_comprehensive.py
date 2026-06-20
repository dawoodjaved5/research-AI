"""Comprehensive regression and integration tests.

Covers: routing correctness (boundary cases), budget guard, search sanitization,
grounding audit, mock clarification flow, follow-up memory, error handling,
config loading, and API-level smoke tests.
"""

from __future__ import annotations

import uuid

import pytest
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.types import Command

from app.budget import BudgetExceeded, enforce_budget, estimate_tokens
from app.config import settings
from app.graph import build_graph, route_after_research, route_after_validation
from app.grounding import build_claim_audit, format_claim_audit
from app.tools.search import sanitize_results, tavily_search


# ── Routing ──────────────────────────────────────────────────────────────────

class TestRoutingBoundaries:
    """Confidence-based and validation routing including all boundary conditions."""

    def test_at_threshold_routes_to_synthesis(self):
        """Score exactly equal to threshold must go to synthesis (inclusive >=)."""
        assert route_after_research({"confidence_score": settings.confidence_threshold}) == "synthesis"

    def test_one_below_threshold_routes_to_validator(self):
        assert route_after_research({"confidence_score": settings.confidence_threshold - 1}) == "validator"

    def test_zero_confidence_routes_to_validator(self):
        assert route_after_research({"confidence_score": 0}) == "validator"

    def test_max_confidence_routes_to_synthesis(self):
        assert route_after_research({"confidence_score": 10}) == "synthesis"

    def test_sufficient_validation_exits(self):
        assert route_after_validation({"validation_result": "sufficient", "attempts": 1}) == "synthesis"

    def test_insufficient_within_limit_loops(self):
        state = {"validation_result": "insufficient", "attempts": settings.max_validation_attempts - 1}
        assert route_after_validation(state) == "research"

    def test_insufficient_at_max_attempts_exits(self):
        state = {"validation_result": "insufficient", "attempts": settings.max_validation_attempts}
        assert route_after_validation(state) == "synthesis"

    def test_missing_confidence_defaults_to_validator(self):
        """Missing confidence_score should default to 0 → validator."""
        assert route_after_research({}) == "validator"


# ── Budget guard ──────────────────────────────────────────────────────────────

class TestBudgetGuard:
    def test_rejects_oversized_text(self, monkeypatch):
        monkeypatch.setattr("app.budget.settings.max_total_tokens", 500)
        with pytest.raises(BudgetExceeded):
            enforce_budget(label="test", prompt_text="x" * 5000, expected_output_tokens=100)

    def test_accepts_normal_prompt(self):
        # Should not raise for a small prompt with a large budget.
        result = enforce_budget(label="test", prompt_text="Tell me about Stripe.", expected_output_tokens=200)
        assert "estimated_input_tokens" in result
        assert "estimated_total_tokens" in result

    def test_returns_token_estimates(self):
        result = enforce_budget(label="test", prompt_text="x" * 400)
        assert result["estimated_input_tokens"] > 0
        assert result["estimated_total_tokens"] > result["estimated_input_tokens"]

    def test_token_estimator_floor(self):
        """Empty text should return the minimum of 1 token."""
        assert estimate_tokens("") == 1

    def test_token_estimator_scale(self):
        """~4 characters per token: (len + 3) // 4."""
        assert estimate_tokens("abcd") == 1       # (4+3)//4 = 1
        assert estimate_tokens("a" * 100) == 25   # (100+3)//4 = 25

    def test_oversized_message_list(self, monkeypatch):
        monkeypatch.setattr("app.budget.settings.max_total_tokens", 200)
        msgs = [HumanMessage(content="x" * 2000)]
        with pytest.raises(BudgetExceeded):
            enforce_budget(label="test", messages=msgs, expected_output_tokens=100)


# ── Search sanitization ───────────────────────────────────────────────────────

class TestSearchSanitization:
    def test_null_bytes_stripped(self):
        results = sanitize_results([{"title": "T", "url": "https://a.test", "content": "hello\x00world"}])
        assert "\x00" not in results[0]["content"]
        assert results[0]["content"] == "hello world"

    def test_whitespace_collapsed(self):
        results = sanitize_results([{"title": "  A\nB  ", "url": "https://a.test", "content": "ok"}])
        assert results[0]["title"] == "A B"

    def test_truncated_to_max(self):
        results = sanitize_results([{"title": "T", "url": "https://a.test", "content": "x" * 5000}])
        assert len(results[0]["content"]) <= 1600

    def test_empty_fields_handled(self):
        results = sanitize_results([{}])
        assert results[0]["title"] == ""
        assert results[0]["url"] == ""
        assert results[0]["content"] == ""

    def test_mock_search_returns_results(self, monkeypatch):
        monkeypatch.setattr("app.tools.search.settings.mock_mode", True)
        results = tavily_search("Tell me about Stripe")
        assert len(results) >= 1
        assert all("content" in r for r in results)

    def test_mock_search_extracts_known_company(self, monkeypatch):
        monkeypatch.setattr("app.tools.search.settings.mock_mode", True)
        results = tavily_search("What is OpenAI working on?")
        assert any("OpenAI" in r["title"] for r in results)


# ── Grounding / claim audit ───────────────────────────────────────────────────

class TestClaimAudit:
    def test_detects_cross_source_support(self):
        audit = build_claim_audit([
            {"url": "mock://a", "content": "Acme expanded payments infrastructure for enterprise customers in 2025."},
            {"url": "mock://b", "content": "Acme expanded payments infrastructure for large enterprise customers this year."},
        ])
        assert audit[0]["support_count"] == 2
        assert audit[0]["support_label"] == "supported_by_multiple_sources"

    def test_single_source_labeled(self):
        audit = build_claim_audit([
            {"url": "mock://a", "content": "Acme announced a new widget product line for consumers in Q3."},
        ])
        # Only one source, so must be single-source.
        assert all(a["support_count"] == 1 for a in audit)
        assert all(a["support_label"] == "single_source_only" for a in audit)

    def test_empty_results_returns_empty_audit(self):
        assert build_claim_audit([]) == []

    def test_format_returns_string(self):
        audit = build_claim_audit([
            {"url": "mock://x", "content": "Acme raised Series B funding from prominent venture capital investors."},
        ])
        text = format_claim_audit(audit)
        assert isinstance(text, str)
        assert "single_source_only" in text or "supported_by_multiple" in text

    def test_format_empty_returns_placeholder(self):
        assert format_claim_audit([]) == "No claim audit available."

    def test_max_claims_capped(self):
        # Push 10 unique results and verify we only get up to max_claims (8 by default)
        results = [
            {"url": f"mock://{i}", "content": f"Sentence number {i} about company revenue growth expansion globally."}
            for i in range(15)
        ]
        audit = build_claim_audit(results, max_claims=8)
        assert len(audit) <= 8


# ── Mock end-to-end graph flows ───────────────────────────────────────────────

class TestMockGraphFlows:
    """Full mock-mode graph runs — no API keys needed."""

    def setup_method(self):
        settings.mock_mode = True
        self.graph = build_graph()

    def teardown_method(self):
        settings.mock_mode = False

    def _config(self):
        return {"configurable": {"thread_id": str(uuid.uuid4())}}

    def test_clear_query_completes(self):
        cfg = self._config()
        result = self.graph.invoke(
            {"messages": [HumanMessage(content="Research Stripe recent developments")], "attempts": 0},
            cfg,
        )
        assert result["messages"][-1].content

    def test_ambiguous_query_interrupts(self):
        cfg = self._config()
        result = self.graph.invoke(
            {"messages": [HumanMessage(content="Tell me about the company")], "attempts": 0},
            cfg,
        )
        assert "__interrupt__" in result

    def test_clarification_resume_preserves_answer(self):
        cfg = self._config()
        self.graph.invoke(
            {"messages": [HumanMessage(content="Tell me about the company")], "attempts": 0},
            cfg,
        )
        resumed = self.graph.invoke(Command(resume="Stripe"), cfg)
        assert resumed["messages"][-1].content
        assert "Stripe" in resumed["messages"][-1].content

    def test_follow_up_accumulates_messages(self):
        cfg = self._config()
        first = self.graph.invoke(
            {"messages": [HumanMessage(content="Research Stripe")], "attempts": 0}, cfg
        )
        second = self.graph.invoke(
            {"messages": [HumanMessage(content="What about their competitors?")], "attempts": 0}, cfg
        )
        assert len(second["messages"]) > len(first["messages"])

    def test_state_has_confidence_score(self):
        cfg = self._config()
        result = self.graph.invoke(
            {"messages": [HumanMessage(content="Tell me about Apple")], "attempts": 0}, cfg
        )
        assert "confidence_score" in result
        assert 0 <= result["confidence_score"] <= 10

    def test_state_has_sources(self):
        cfg = self._config()
        result = self.graph.invoke(
            {"messages": [HumanMessage(content="Tell me about Google")], "attempts": 0}, cfg
        )
        assert "sources" in result
        assert isinstance(result["sources"], list)


# ── Config ───────────────────────────────────────────────────────────────────

class TestConfig:
    def test_confidence_threshold_is_int(self):
        assert isinstance(settings.confidence_threshold, int)

    def test_max_validation_attempts_positive(self):
        assert settings.max_validation_attempts > 0

    def test_search_timeout_positive(self):
        assert settings.search_timeout_seconds > 0

    def test_max_input_tokens_minimum(self):
        assert settings.max_input_tokens >= 500

    def test_max_total_tokens_minimum(self):
        assert settings.max_total_tokens >= 1000


# ── Graph compilation ─────────────────────────────────────────────────────────

def test_graph_compiles():
    """Ensures the graph wiring is valid end to end."""
    g = build_graph()
    assert g is not None
