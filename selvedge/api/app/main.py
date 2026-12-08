"""FastAPI application entry point."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.rate_limit import RateLimitMiddleware
from app.routes import products

settings = get_settings()

app = FastAPI(
    title="Selvedge API",
    version="0.1.0",
    description=(
        "Catalog and explainable recommendations. Every recommendation score "
        "is the weighted sum of precomputed tags, co-purchase and price signals."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)
app.add_middleware(
    RateLimitMiddleware,
    limit=settings.rate_limit_per_minute,
    enabled=settings.rate_limit_enabled,
)

app.include_router(products.router)


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok"}
