"""LLM factory.

Centralises model construction so every agent talks to the same provider and
model configuration. Swap the provider here (or via LLM_PROVIDER env var) if
you change vendors.

Supported providers (set via LLM_PROVIDER env var):
  - "openai"  → langchain_openai.ChatOpenAI          (default)
  - "google"  → langchain_google_genai.ChatGoogleGenerativeAI
  - "groq"    → langchain_groq.ChatGroq               (free tier, fast)
"""

from langchain_core.language_models.chat_models import BaseChatModel

from app.config import settings


def get_llm(temperature: float | None = None) -> BaseChatModel:
    """Return a chat model configured from application settings."""
    temp = settings.llm_temperature if temperature is None else temperature
    provider = settings.llm_provider.lower()

    if provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=settings.llm_model,
            temperature=temp,
            google_api_key=settings.google_api_key.get_secret_value(),
        )

    if provider == "groq":
        from langchain_groq import ChatGroq

        return ChatGroq(
            model=settings.llm_model,
            temperature=temp,
            api_key=settings.groq_api_key.get_secret_value(),
        )

    # Default: OpenAI
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=settings.llm_model,
        temperature=temp,
        api_key=settings.openai_api_key.get_secret_value(),
    )
