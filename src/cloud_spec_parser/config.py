from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
        """Application configuration loaded from environment variables or .env."""

        model_config = SettingsConfigDict(
            env_file=".env",
            env_file_encoding="utf-8",
            extra="ignore",
        )

        gemini_api_key: str = ""
        gemini_model: str = "gemini-2.5-flash"
        request_timeout_seconds: int = 30
        max_retries: int = 3


@lru_cache
def get_settings() -> Settings:
        """Return cached settings instance so .env is read only once."""
        return Settings()