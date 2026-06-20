"""Cross-source agreement helpers for grounded synthesis.

This is intentionally lightweight: it provides a deterministic audit trail that
the evaluator can inspect without requiring another model call.
"""

import re

WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9&.-]+")


def _keywords(text: str) -> set[str]:
    stopwords = {
        "about",
        "after",
        "also",
        "and",
        "are",
        "from",
        "has",
        "have",
        "into",
        "its",
        "that",
        "the",
        "their",
        "this",
        "with",
    }
    return {word.lower() for word in WORD_RE.findall(text) if len(word) > 3 and word.lower() not in stopwords}


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+", text) if len(part.strip()) > 40]


def build_claim_audit(results: list[dict], max_claims: int = 8) -> list[dict]:
    """Return simple source-support labels for prominent search-result claims."""
    candidates: list[tuple[str, str, set[str]]] = []
    for result in results:
        url = result.get("url", "")
        for sentence in _sentences(result.get("content", ""))[:3]:
            candidates.append((sentence, url, _keywords(sentence)))

    audits = []
    for claim, source_url, claim_terms in candidates:
        if not claim_terms:
            continue
        supporting_urls = {source_url}
        for other_claim, other_url, other_terms in candidates:
            if other_url == source_url:
                continue
            overlap = claim_terms & other_terms
            if len(overlap) >= 3 or (claim_terms and len(overlap) / len(claim_terms) >= 0.45):
                supporting_urls.add(other_url)

        support_count = len(supporting_urls)
        if support_count >= 2:
            label = "supported_by_multiple_sources"
        else:
            label = "single_source_only"

        audits.append(
            {
                "claim": claim[:280],
                "support_label": label,
                "supporting_urls": sorted(supporting_urls),
                "support_count": support_count,
            }
        )

    unique: dict[str, dict] = {}
    for audit in sorted(audits, key=lambda item: item["support_count"], reverse=True):
        normalized = " ".join(audit["claim"].lower().split())[:120]
        unique.setdefault(normalized, audit)
    return list(unique.values())[:max_claims]


def format_claim_audit(audits: list[dict]) -> str:
    if not audits:
        return "No claim audit available."
    lines = []
    for audit in audits:
        urls = ", ".join(audit["supporting_urls"][:3])
        lines.append(f"- {audit['support_label']} ({audit['support_count']} source(s)): {audit['claim']} Sources: {urls}")
    return "\n".join(lines)
