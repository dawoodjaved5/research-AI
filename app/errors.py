"""Application-level exceptions with user-safe messages."""


class ResearchAssistantError(Exception):
    """Base class for expected assistant failures."""

    user_message = "Something went wrong while processing your request."


class BudgetExceeded(ResearchAssistantError):
    """Raised when a request is projected to exceed the configured token budget."""

    user_message = (
        "This request is too large for the configured per-query budget. "
        "Please narrow the question or increase the budget settings."
    )


class SearchUnavailable(ResearchAssistantError):
    """Raised when web search cannot return usable results."""

    user_message = (
        "Search is temporarily unavailable, so I cannot produce a properly "
        "grounded answer right now. Please try again shortly."
    )
