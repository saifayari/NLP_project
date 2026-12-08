"""Shared, environment-driven configuration for the Selvedge pipeline."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or ``.env``."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = (
        "postgresql+psycopg://selvedge:selvedge@localhost:55433/selvedge"
    )
    data_dir: Path = PROJECT_ROOT / "data"

    hf_dataset: str = "McAuley-Lab/Amazon-Reviews-2023"
    hf_category: str = "Clothing_Shoes_and_Jewelry"
    target_asin: str = "B00RLSCLJM"

    subset_size: int = Field(default=20_000, gt=0)
    min_user_reviews: int = Field(default=5, ge=1)
    min_item_reviews: int = Field(default=5, ge=1)
    top_neighbors: int = Field(default=50, gt=0)
    min_co_reviewers: int = Field(default=3, ge=1)
    random_seed: int = Field(default=42, ge=0)

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def interim_dir(self) -> Path:
        return self.data_dir / "interim"

    @property
    def processed_dir(self) -> Path:
        return self.data_dir / "processed"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return one immutable-by-convention settings instance per process."""

    return Settings()
