from __future__ import annotations

import os
from pathlib import Path

import psycopg
from dotenv import dotenv_values
from sqlalchemy import text

API_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = API_DIR.parent
ENV = dotenv_values(PROJECT_ROOT / ".env")
BASE_URL = os.environ.get("DATABASE_URL") or ENV.get(
    "DATABASE_URL", "postgresql+psycopg://selvedge:selvedge@localhost:55433/selvedge"
)
TEST_URL = os.environ.get("TEST_DATABASE_URL") or BASE_URL.rsplit("/", 1)[0] + "/selvedge_test"
os.environ["DATABASE_URL"] = TEST_URL
os.environ["RATE_LIMIT_ENABLED"] = "false"

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.main import app
from app.models import ItemNeighbor, Product


def _ensure_test_database() -> None:
    dsn = TEST_URL.replace("postgresql+psycopg", "postgresql")
    admin_dsn = dsn.rsplit("/", 1)[0] + "/postgres"
    db_name = dsn.rsplit("/", 1)[1]
    with psycopg.connect(admin_dsn, autocommit=True) as connection:
        exists = connection.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (db_name,)
        ).fetchone()
        if not exists:
            connection.execute(f'CREATE DATABASE "{db_name}"')


@pytest.fixture(scope="session", autouse=True)
def database() -> None:
    _ensure_test_database()
    config = Config(str(API_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(API_DIR / "alembic"))
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    yield


@pytest.fixture(scope="session", autouse=True)
def seed(database: None) -> None:
    session: Session = SessionLocal()
    try:
        session.execute(text("TRUNCATE item_neighbors, products CASCADE"))
        products = [
            Product(
                asin="A000000001",
                title="Selvedge Denim Jacket",
                brand="Indigo Works",
                category="Women",
                price=120,
                image_url="https://example.com/a.jpg",
                description="Raw selvedge denim jacket in deep indigo.",
            ),
            Product(
                asin="B000000002",
                title="Indigo Straight Jeans",
                brand="Indigo Works",
                category="Women",
                price=110,
                image_url="https://example.com/b.jpg",
                description="Straight leg indigo denim jeans.",
            ),
            Product(
                asin="C000000003",
                title="Leather Belt",
                brand="Oak & Co",
                category="Women",
                price=60,
                image_url="https://example.com/c.jpg",
                description="Full grain leather belt.",
            ),
            Product(
                asin="D000000004",
                title="Denim Shirt",
                brand="Indigo Works",
                category="Men",
                price=130,
                image_url="https://example.com/d.jpg",
                description="Indigo denim shirt with snap buttons.",
            ),
            Product(
                asin="E000000005",
                title="Cotton Tee",
                brand="Plain Goods",
                category="Women",
                price=30,
                image_url="https://example.com/e.jpg",
                description="Simple cotton t-shirt.",
            ),
            Product(
                asin="F000000006",
                title="Wool Scarf",
                brand="North Loom",
                category="Women",
                price=45,
                image_url="https://example.com/f.jpg",
                description="Soft wool scarf for cold days.",
            ),
        ]
        session.add_all(products)
        session.flush()
        neighbors = [
            ("A000000001", "B000000002", "tags", 0.8, {"shared_terms": ["denim", "indigo"]}),
            ("A000000001", "B000000002", "co", 0.6, {"co_reviewers": 12, "lift": 2.5}),
            ("A000000001", "B000000002", "price", 0.5, {"price_a": 120, "price_b": 110}),
            ("A000000001", "C000000003", "tags", 0.2, {"shared_terms": ["leather"]}),
            ("A000000001", "C000000003", "co", 0.1, {"co_reviewers": 4, "lift": 1.2}),
            ("A000000001", "C000000003", "price", 1.0, {"price_a": 120, "price_b": 60}),
            ("A000000001", "D000000004", "tags", 0.7, {"shared_terms": ["denim", "shirt"]}),
            ("A000000001", "D000000004", "price", 0.7, {"price_a": 120, "price_b": 130}),
            ("A000000001", "E000000005", "tags", 0.4, {"shared_terms": ["cotton"]}),
            ("A000000001", "E000000005", "co", 0.3, {"co_reviewers": 8, "lift": 1.8}),
            ("A000000001", "E000000005", "price", 0.2, {"price_a": 120, "price_b": 30}),
            ("F000000006", "B000000002", "tags", 0.9, {"shared_terms": ["wool"]}),
            ("F000000006", "B000000002", "price", 0.8, {"price_a": 45, "price_b": 110}),
            ("F000000006", "C000000003", "tags", 0.5, {"shared_terms": ["warm"]}),
            ("F000000006", "C000000003", "price", 0.5, {"price_a": 45, "price_b": 60}),
        ]
        session.add_all(
            [
                ItemNeighbor(
                    asin=row[0],
                    neighbor_asin=row[1],
                    component=row[2],
                    score=row[3],
                    evidence=row[4],
                )
                for row in neighbors
            ]
        )
        session.commit()
    finally:
        session.close()
    yield


@pytest.fixture(scope="session")
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client
