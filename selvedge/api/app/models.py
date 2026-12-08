"""SQLAlchemy models for the Selvedge catalog and neighbor graph."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Numeric,
    PrimaryKeyConstraint,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Product(Base):
    __tablename__ = "products"

    asin: Mapped[str] = mapped_column(String(32), primary_key=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    brand: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    category: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    image_url: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")


class ItemNeighbor(Base):
    __tablename__ = "item_neighbors"
    __table_args__ = (
        PrimaryKeyConstraint("asin", "neighbor_asin", "component"),
        CheckConstraint(
            "component IN ('tags', 'co', 'price')",
            name="ck_item_neighbors_component",
        ),
        Index("ix_item_neighbors_asin_component", "asin", "component"),
        Index("ix_item_neighbors_neighbor_asin", "neighbor_asin"),
    )

    asin: Mapped[str] = mapped_column(
        String(32), ForeignKey("products.asin", ondelete="CASCADE"), nullable=False
    )
    neighbor_asin: Mapped[str] = mapped_column(
        String(32), ForeignKey("products.asin", ondelete="CASCADE"), nullable=False
    )
    component: Mapped[str] = mapped_column(String(8), nullable=False)
    score: Mapped[float] = mapped_column(nullable=False)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
