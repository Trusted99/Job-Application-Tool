
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict


# Project root directory
PROJECT_ROOT = Path(__file__).resolve().parents[3]
ENV_FILE = PROJECT_ROOT / ".env"

# Make the existing root .env available to the environment-backed credential
# framework. Explicit process environment variables retain precedence.
load_dotenv(ENV_FILE, override=False)


class Settings(BaseSettings):
    """Central application configuration."""

    app_name: str = "Career Intelligence Hub"
    app_env: str = "development"
    debug: bool = True

    database_url: str = (
        "sqlite:///data/database/career_intelligence.db"
    )

    ai_provider: str | None = None
    ai_api_key: str | None = None

    log_level: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""

    return Settings()


def reload_environment() -> Settings:
    """Reload the root environment file and return fresh application settings."""
    load_dotenv(ENV_FILE, override=False)
    get_settings.cache_clear()
    return get_settings()


settings = get_settings()
