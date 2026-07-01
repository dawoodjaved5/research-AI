"""Application configuration.

Settings are loaded from environment variables (and a local .env file in
development). See `.env.example` for the full list of supported variables.
"""

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- Provider credentials -------------------------------------------------
    openai_api_key: SecretStr = SecretStr("")
    tavily_api_key: SecretStr = SecretStr("")
    google_api_key: SecretStr = SecretStr("")
    groq_api_key: SecretStr = SecretStr("")

    # --- Model selection ------------------------------------------------------
    llm_provider: str = "openai"  # "openai", "google", or "groq"
    llm_model: str = "gpt-4o-mini"
    llm_temperature: float = 0.2
    mock_mode: bool = False

    # --- Research behaviour ---------------------------------------------------
    max_search_results: int = 5
    max_validation_attempts: int = 3
    confidence_threshold: int = 6
    search_timeout_seconds: float = 10.0
    search_max_retries: int = 2
    search_backoff_seconds: float = 0.5
    max_context_messages: int = 8
    max_raw_research_chars: int = 6000

    # --- Per-query budget guard ----------------------------------------------
    max_input_tokens: int = Field(default=7000, ge=500)
    max_output_tokens: int = Field(default=1200, ge=100)
    max_total_tokens: int = Field(default=8000, ge=1000)

    # --- Checkpointing / Persistence ------------------------------------------
    checkpoint_db_path: str = "checkpoints.sqlite"

    # --- Server ---------------------------------------------------------------
    host: str = "0.0.0.0"
    port: int = 8000


settings = Settings()
