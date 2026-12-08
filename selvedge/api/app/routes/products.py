"""Product catalog and explainable recommendation endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import ItemNeighbor, Product
from app.schemas import (
    CoComponent,
    PriceComponent,
    ProductListOut,
    ProductOut,
    RecommendationComponents,
    RecommendationItem,
    RecommendationResponse,
    TagsComponent,
)
from app.scoring import MergedItem, Weights, merge_neighbor_rows, rank_items

router = APIRouter(prefix="/api/products", tags=["products"])
settings = get_settings()
PAGE_SIZE = 24


def _product_query(q: str | None, category: str | None) -> Select[tuple[Product]]:
    statement = select(Product)
    if q:
        pattern = f"%{q.strip()}%"
        statement = statement.where(
            Product.title.ilike(pattern)
            | Product.brand.ilike(pattern)
            | Product.description.ilike(pattern)
        )
    if category:
        statement = statement.where(Product.category == category)
    return statement


@router.get("", response_model=ProductListOut, summary="Search the catalog")
def list_products(
    db: Annotated[Session, Depends(get_db)],
    q: Annotated[str | None, Query(max_length=200)] = None,
    category: Annotated[str | None, Query(max_length=255)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
) -> ProductListOut:
    statement = _product_query(q, category)
    total = int(
        db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    )
    items = list(
        db.scalars(
            statement.order_by(Product.title, Product.asin)
            .offset((page - 1) * PAGE_SIZE)
            .limit(PAGE_SIZE)
        )
    )
    pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    categories = list(
        db.scalars(
            select(Product.category)
            .group_by(Product.category)
            .order_by(func.count(Product.asin).desc(), Product.category)
            .limit(50)
        )
    )
    return ProductListOut(
        items=[ProductOut.model_validate(item) for item in items],
        page=page,
        page_size=PAGE_SIZE,
        total=total,
        pages=pages,
        query=q,
        category=category,
        categories=categories,
    )


def _get_product(db: Session, asin: str) -> Product:
    product = db.get(Product, asin)
    if product is None:
        raise HTTPException(status_code=404, detail=f"Unknown ASIN: {asin}")
    return product


def _popular_in_category(
    db: Session, category: str, excluded: set[str], limit: int
) -> list[Product]:
    """Cold-start fallback ordered by co-purchase graph degree."""

    if limit <= 0:
        return []
    degree = (
        select(
            ItemNeighbor.neighbor_asin.label("asin"),
            func.count().label("degree"),
        )
        .where(ItemNeighbor.component == "co")
        .group_by(ItemNeighbor.neighbor_asin)
        .subquery()
    )
    statement = (
        select(Product)
        .outerjoin(degree, Product.asin == degree.c.asin)
        .where(Product.category == category)
        .order_by(func.coalesce(degree.c.degree, 0).desc(), Product.asin)
        .limit(limit + len(excluded))
    )
    products = list(db.scalars(statement))
    return [product for product in products if product.asin not in excluded][:limit]


def _component_payload(item: MergedItem, product: Product) -> RecommendationComponents:
    tags = item.components["tags"]
    co = item.components["co"]
    price = item.components["price"]
    shared_terms = tags.evidence.get("shared_terms") or []
    co_reviewers = int(co.evidence.get("co_reviewers") or 0)
    lift_value = co.evidence.get("lift")
    return RecommendationComponents(
        tags=TagsComponent(
            score=tags.score,
            shared_terms=[str(term) for term in shared_terms],
        ),
        co=CoComponent(
            score=co.score,
            co_reviewers=co_reviewers,
            lift=float(lift_value) if lift_value is not None else None,
        ),
        price=PriceComponent(
            score=price.score,
            price_a=(
                float(price.evidence["price_a"])
                if price.evidence.get("price_a") is not None
                else None
            ),
            price_b=(
                float(price.evidence["price_b"])
                if price.evidence.get("price_b") is not None
                else float(product.price)
            ),
        ),
    )


@router.get(
    "/{asin}/recommendations",
    response_model=RecommendationResponse,
    summary="Rank neighbors with the user's weights",
)
def recommendations(
    asin: str,
    db: Annotated[Session, Depends(get_db)],
    w_tags: Annotated[float, Query(ge=0, le=10)] = settings.default_weight_tags,
    w_co: Annotated[float, Query(ge=0, le=10)] = settings.default_weight_co,
    w_price: Annotated[float, Query(ge=0, le=10)] = settings.default_weight_price,
    limit: Annotated[int, Query(ge=1, le=20)] = 4,
) -> RecommendationResponse:
    seed = _get_product(db, asin)
    weights = Weights(tags=w_tags, co=w_co, price=w_price)
    if weights.total <= 0:
        raise HTTPException(
            status_code=422,
            detail="At least one weight must be greater than zero.",
        )

    rows = db.execute(
        select(
            ItemNeighbor.neighbor_asin,
            ItemNeighbor.component,
            ItemNeighbor.score,
            ItemNeighbor.evidence,
        ).where(ItemNeighbor.asin == asin)
    ).mappings()
    merged = merge_neighbor_rows(rows)
    has_co_neighbors = any(
        item.components["co"].score > 0 or item.components["co"].evidence
        for item in merged.values()
    )
    ranked = rank_items(
        merged.values(),
        weights,
        limit=limit,
        seed_asin=asin,
        has_co_neighbors=has_co_neighbors,
    )

    neighbor_asins = [item.asin for item, _ in ranked]
    products = {
        product.asin: product
        for product in db.scalars(
            select(Product).where(Product.asin.in_(neighbor_asins))
        )
    }

    items: list[RecommendationItem] = []
    for item, score in ranked:
        product = products.get(item.asin)
        if product is None:
            continue
        items.append(
            RecommendationItem(
                asin=product.asin,
                title=product.title,
                image_url=product.image_url,
                price=product.price,
                score=score,
                components=_component_payload(item, product),
            )
        )

    if not has_co_neighbors and len(items) < limit:
        excluded = {asin, *(item.asin for item in items)}
        for product in _popular_in_category(
            db, seed.category, excluded, limit - len(items)
        ):
            items.append(
                RecommendationItem(
                    asin=product.asin,
                    title=product.title,
                    image_url=product.image_url,
                    price=product.price,
                    score=0.0,
                    components=RecommendationComponents(
                        tags=TagsComponent(score=0),
                        co=CoComponent(score=0),
                        price=PriceComponent(
                            score=0,
                            price_a=float(seed.price),
                            price_b=float(product.price),
                        ),
                    ),
                    source="popular_fallback",
                    note=(
                        f"Popular in {seed.category}: shown because this item has "
                        "no co-purchase neighbors."
                    ),
                )
            )

    return RecommendationResponse(
        asin=asin,
        items=items,
        weights={"tags": w_tags, "co": w_co, "price": w_price},
    )


@router.get("/{asin}", response_model=ProductOut, summary="Get one product")
def get_product(
    asin: str, db: Annotated[Session, Depends(get_db)]
) -> ProductOut:
    return ProductOut.model_validate(_get_product(db, asin))
