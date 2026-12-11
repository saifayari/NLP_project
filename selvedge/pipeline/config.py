"""Shared, environment-driven configuration for the Selvedge pipeline."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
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
    hf_metadata_file: str = (
        "raw/meta_categories/meta_Clothing_Shoes_and_Jewelry.jsonl"
    )
    hf_reviews_file: str = (
        "raw/review_categories/Clothing_Shoes_and_Jewelry.jsonl"
    )
    metadata_filename: str = "meta_Clothing_Shoes_and_Jewelry.jsonl.gz"
    metadata_2018_filename: str = "meta_Clothing_Shoes_and_Jewelry_2018.json.gz"
    reviews_filename: str = "Clothing_Shoes_and_Jewelry.jsonl.gz"
    target_asin: str = "B00RLSCLJM"
    replacement_asin: str = "B08JJJV897"

    subset_size: int = Field(default=20_000, gt=0)
    min_user_reviews: int = Field(default=5, ge=1)
    min_item_reviews: int = Field(default=5, ge=1)
    top_neighbors: int = Field(default=50, gt=0)
    min_co_reviewers: int = Field(default=3, ge=1)
    co_shrinkage: float = Field(default=0.0, ge=0)
    random_seed: int = Field(default=42, ge=0)

    # Content (TF-IDF) representation configuration (Phase 4).
    content_fields: list[str] = Field(
        default_factory=lambda: ["title", "description", "category", "brand"]
    )
    content_field_weights: dict[str, float] = Field(
        default_factory=lambda: {
            "title": 3.0,
            "category": 2.0,
            "description": 1.0,
            "brand": 1.0,
        }
    )
    content_remove_measurements: bool = True
    content_remove_marketing: bool = True
    content_max_description_tokens: int = Field(default=60, ge=0)
    content_min_df: int = Field(default=2, ge=1)
    content_max_features: int = Field(default=200_000, gt=0)
    content_ngram_max: int = Field(default=2, ge=1)

    default_weight_tags: float = Field(default=1, ge=0, le=10)
    default_weight_co: float = Field(default=8, ge=0, le=10)
    default_weight_price: float = Field(default=1, ge=0, le=10)

    @field_validator("data_dir")
    @classmethod
    def resolve_data_dir(cls, value: Path) -> Path:
        return value if value.is_absolute() else (PROJECT_ROOT / value).resolve()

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
