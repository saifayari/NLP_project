"""Pydantic request and response models for the public API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    asin: str
    title: str
    brand: str
    category: str
    price: float
    image_url: str
    description: str


class ProductListOut(BaseModel):
    items: list[ProductOut]
    page: int
    page_size: int
    total: int
    pages: int
    query: str | None = None
    category: str | None = None
    categories: list[str] = Field(default_factory=list)


class TagsComponent(BaseModel):
    score: float = Field(ge=0, le=1)
    shared_terms: list[str] = Field(default_factory=list)


class CoComponent(BaseModel):
    score: float = Field(ge=0, le=1)
    co_reviewers: int = Field(default=0, ge=0)
    lift: float | None = None


class PriceComponent(BaseModel):
    score: float = Field(ge=0, le=1)
    price_a: float | None = None
    price_b: float | None = None


class RecommendationComponents(BaseModel):
    tags: TagsComponent
    co: CoComponent
    price: PriceComponent


class RecommendationItem(BaseModel):
    asin: str
    title: str
    image_url: str
    price: float
    score: float = Field(ge=0, le=1)
    components: RecommendationComponents
    source: Literal["neighbor", "popular_fallback"] = "neighbor"
    note: str | None = None


class RecommendationResponse(BaseModel):
    asin: str
    items: list[RecommendationItem]
    weights: dict[str, float]
