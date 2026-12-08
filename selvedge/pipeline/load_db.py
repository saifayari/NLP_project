"""Load the precomputed catalog and neighbor graph into PostgreSQL.

The schema is owned by Alembic. This script only truncates and fills it.
"""

from __future__ import annotations

import json
import time
from typing import Any

import pandas as pd
import psycopg

from pipeline.config import Settings, get_settings


def dsn_from_settings(settings: Settings) -> str:
    return settings.database_url.replace("postgresql+psycopg://", "postgresql://")


def _copy_products(
    cursor: psycopg.Cursor[Any], products: pd.DataFrame
) -> None:
    with cursor.copy(
        "COPY products (asin, title, brand, category, price, image_url, description) "
        "FROM STDIN"
    ) as copy:
        for row in products.itertuples(index=False):
            copy.write_row(
                (
                    row.asin,
                    row.title,
                    row.brand,
                    row.category,
                    float(row.price),
                    row.image_url,
                    row.description,
                )
            )


def _copy_neighbors(
    cursor: psycopg.Cursor[Any], neighbors: pd.DataFrame
) -> None:
    with cursor.copy(
        "COPY item_neighbors (asin, neighbor_asin, component, score, evidence) "
        "FROM STDIN"
    ) as copy:
        for row in neighbors.itertuples(index=False):
            evidence = row.evidence
            if not isinstance(evidence, str):
                evidence = json.dumps(evidence, ensure_ascii=False)
            copy.write_row(
                (
                    row.asin,
                    row.neighbor_asin,
                    row.component,
                    float(row.score),
                    evidence,
                )
            )


def load(settings: Settings) -> dict[str, int]:
    products_path = settings.processed_dir / "products.parquet"
    neighbors_path = settings.processed_dir / "item_neighbors.parquet"
    products = pd.read_parquet(products_path)
    neighbors = pd.read_parquet(neighbors_path)

    start = time.time()
    with psycopg.connect(dsn_from_settings(settings)) as connection:
        with connection.cursor() as cursor:
            cursor.execute("TRUNCATE item_neighbors, products CASCADE")
            _copy_products(cursor, products)
            _copy_neighbors(cursor, neighbors)
        connection.commit()
        with connection.cursor() as cursor:
            cursor.execute("SELECT count(*) FROM products")
            product_count = int(cursor.fetchone()[0])
            cursor.execute("SELECT count(*) FROM item_neighbors")
            neighbor_count = int(cursor.fetchone()[0])

    result = {
        "products": product_count,
        "neighbors": neighbor_count,
        "seconds": int(time.time() - start),
    }
    print(
        f"Loaded {product_count:,} products and {neighbor_count:,} neighbor rows "
        f"in {result['seconds']}s."
    )
    return result


def main() -> None:
    load(get_settings())


if __name__ == "__main__":
    main()
