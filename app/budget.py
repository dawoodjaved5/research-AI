"""Lightweight per-query token budget checks.

The guard deliberately uses a conservative local estimate so it works in tests
and mock mode without calling provider-specific tokenizers.
"""

from collections.abc import Iterable

from langchain_core.messages import BaseMessage

from app.config import settings
from app.errors import BudgetExceeded
from app.observability import get_logger

logger = get_logger(__name__)


def estimate_tokens(text: str) -> int:
    """Approximate tokens from characters with a small floor for empty prompts."""
    return max(1, (len(text) + 3) // 4)


def estimate_message_tokens(messages: Iterable[BaseMessage]) -> int:
    return sum(estimate_tokens(str(message.content)) + 4 for message in messages)


def enforce_budget(
    *,
    label: str,
    prompt_text: str = "",
    messages: Iterable[BaseMessage] = (),
    expected_output_tokens: int | None = None,
) -> dict:
    """Raise BudgetExceeded if projected usage violates configured limits."""
    input_tokens = estimate_tokens(prompt_text) + estimate_message_tokens(messages)
    output_tokens = expected_output_tokens or settings.max_output_tokens
    total_tokens = input_tokens + output_tokens

    if input_tokens > settings.max_input_tokens or total_tokens > settings.max_total_tokens:
        logger.warning(
            "budget_exceeded",
            extra={
                "label": label,
                "estimated_input_tokens": input_tokens,
                "estimated_total_tokens": total_tokens,
                "max_input_tokens": settings.max_input_tokens,
                "max_total_tokens": settings.max_total_tokens,
            },
        )
        raise BudgetExceeded(
            f"{label} projected {total_tokens} tokens "
            f"({input_tokens} input), over budget {settings.max_total_tokens}"
        )

    return {
        "estimated_input_tokens": input_tokens,
        "estimated_total_tokens": total_tokens,
    }
