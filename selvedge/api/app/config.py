"""API configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class ApiSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = (
        "postgresql+psycopg://selvedge:selvedge@localhost:55433/selvedge"
    )
    cors_origins: str = "http://localhost:3000"
    rate_limit_per_minute: int = Field(default=300, gt=0)
    rate_limit_enabled: bool = True

    default_weight_tags: float = Field(default=1, ge=0, le=10)
    default_weight_co: float = Field(default=8, ge=0, le=10)
    default_weight_price: float = Field(default=1, ge=0, le=10)

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> ApiSettings:
    return ApiSettings()
