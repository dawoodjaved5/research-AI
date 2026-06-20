"""Web search tool backed by the Tavily API.

The research agent uses this to gather news, financials and recent
developments about a company. Search output is treated as untrusted input.
"""

import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout

try:
    from tavily import TavilyClient
except ImportError:  # pragma: no cover - exercised in minimal/mock installs
    TavilyClient = None

from app.config import settings
from app.errors import SearchUnavailable
from app.observability import get_logger

logger = get_logger(__name__)
_client = None


def _get_client():
    global _client
    if _client is None:
        if TavilyClient is None:
            raise SearchUnavailable("tavily-python is not installed")
        api_key = settings.tavily_api_key.get_secret_value()
        if not api_key:
            raise SearchUnavailable("TAVILY_API_KEY is not configured")
        _client = TavilyClient(api_key=api_key)
    return _client


def _mock_results(query: str) -> list[dict]:
    company = query.split()[0].strip(" ?!.:,;") or "the company"
    return [
        {
            "title": f"{company} company overview",
            "url": "mock://company-overview",
            "content": (
                f"{company} is discussed in recent company research coverage with emphasis on "
                "strategy, product direction, market position, and leadership updates."
            ),
        },
        {
            "title": f"{company} recent developments",
            "url": "mock://recent-developments",
            "content": (
                f"Recent reports about {company} highlight product investment, customer growth, "
                "competitive pressure, and the need to verify financial claims against primary sources."
            ),
        },
    ]


def _clean_text(value: str, max_chars: int = 1200) -> str:
    cleaned = " ".join(str(value).replace("\x00", " ").split())
    return cleaned[:max_chars]


def sanitize_results(results: list[dict]) -> list[dict]:
    sanitized = []
    for result in results:
        sanitized.append(
            {
                "title": _clean_text(result.get("title", ""), 240),
                "url": _clean_text(result.get("url", ""), 500),
                "content": _clean_text(result.get("content", ""), 1600),
            }
        )
    return sanitized


def tavily_search(query: str, max_results: int | None = None) -> list[dict]:
    """Run a web search and return a list of result dicts.

    Each result contains at least `title`, `url` and `content` keys.
    """
    if settings.mock_mode:
        return _mock_results(query)[: max_results or settings.max_search_results]

    result_count = max_results or settings.max_search_results
    last_error: Exception | None = None
    for attempt in range(settings.search_max_retries + 1):
        try:
            executor = ThreadPoolExecutor(max_workers=1)
            future = executor.submit(
                _get_client().search,
                query=query,
                max_results=result_count,
                search_depth="advanced",
            )
            try:
                response = future.result(timeout=settings.search_timeout_seconds)
            finally:
                executor.shutdown(wait=False, cancel_futures=True)
            return sanitize_results(response.get("results", []))
        except FutureTimeout as exc:
            last_error = exc
            logger.warning(
                "search_attempt_timed_out",
                extra={"attempt": attempt + 1, "max_attempts": settings.search_max_retries + 1},
            )
        except Exception as exc:
            last_error = exc
            logger.warning(
                "search_attempt_failed",
                extra={"attempt": attempt + 1, "max_attempts": settings.search_max_retries + 1},
            )
        if attempt < settings.search_max_retries:
            time.sleep(settings.search_backoff_seconds * (2**attempt))

    raise SearchUnavailable(str(last_error))
