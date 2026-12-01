from functools import lru_cache
from typing import Annotated, List
from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    APP_NAME: str = "NeuroRoute API"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: Annotated[List[str], NoDecode] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    GEMINI_FAST_MODEL: str = "gemini-3.5-flash-lite"
    GEMINI_TIMEOUT_SECONDS: float = 15.0
    GEMINI_MAX_RETRIES: int = 2
    GEMINI_RETRY_BASE_DELAY_SECONDS: float = 1.0
    DATABASE_PATH: str = "neuroroute.db"
    DATABASE_URL: str = ""
    CONFIDENCE_ESCALATION_THRESHOLD: int = 65
    DEFAULT_MAX_INPUT_TOKENS: int = 8000
    DEFAULT_MAX_OUTPUT_TOKENS: int = 4096
    DEFAULT_MAX_TOTAL_TOKENS: int = 12000
    DEFAULT_MAX_EXECUTION_TIME_MS: float = 30000.0
    DEFAULT_MAX_ESTIMATED_COST_USD: float = 0.05
    PRICING_VERSION: str = "gemini-public-2026-q4"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | List[str]) -> List[str]:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
