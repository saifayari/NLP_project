"""Create products and item_neighbors.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-08
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "products",
        sa.Column("asin", sa.String(length=32), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("brand", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=255), nullable=False),
        sa.Column("price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("image_url", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("asin"),
    )
    op.create_index("ix_products_category", "products", ["category"], unique=False)

    op.create_table(
        "item_neighbors",
        sa.Column("asin", sa.String(length=32), nullable=False),
        sa.Column("neighbor_asin", sa.String(length=32), nullable=False),
        sa.Column("component", sa.String(length=8), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column(
            "evidence", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.CheckConstraint(
            "component IN ('tags', 'co', 'price')",
            name="ck_item_neighbors_component",
        ),
        sa.ForeignKeyConstraint(["asin"], ["products.asin"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["neighbor_asin"], ["products.asin"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("asin", "neighbor_asin", "component"),
    )
    op.create_index(
        "ix_item_neighbors_asin_component",
        "item_neighbors",
        ["asin", "component"],
        unique=False,
    )
    op.create_index(
        "ix_item_neighbors_neighbor_asin",
        "item_neighbors",
        ["neighbor_asin"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_item_neighbors_neighbor_asin", table_name="item_neighbors")
    op.drop_index("ix_item_neighbors_asin_component", table_name="item_neighbors")
    op.drop_table("item_neighbors")
    op.drop_index("ix_products_category", table_name="products")
    op.drop_table("products")
