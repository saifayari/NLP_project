from __future__ import annotations

from fastapi.testclient import TestClient


def test_list_products(client: TestClient) -> None:
    response = client.get("/api/products")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 6
    assert len(body["items"]) == 6
    assert body["page"] == 1


def test_search_and_category_filter(client: TestClient) -> None:
    response = client.get("/api/products", params={"q": "denim"})
    assert response.status_code == 200
    assert response.json()["total"] == 3

    response = client.get("/api/products", params={"category": "Women"})
    assert response.status_code == 200
    assert response.json()["total"] == 5

    response = client.get("/api/products", params={"q": "nothing-matches"})
    assert response.status_code == 200
    assert response.json()["items"] == []


def test_product_detail_and_404(client: TestClient) -> None:
    response = client.get("/api/products/A000000001")
    assert response.status_code == 200
    assert response.json()["title"] == "Selvedge Denim Jacket"

    response = client.get("/api/products/NO-SUCH-ASIN")
    assert response.status_code == 404


def test_recommendations_default(client: TestClient) -> None:
    response = client.get("/api/products/A000000001/recommendations")
    assert response.status_code == 200
    body = response.json()
    assert body["asin"] == "A000000001"
    assert len(body["items"]) == 4
    assert body["items"][0]["asin"] == "B000000002"
    components = body["items"][0]["components"]
    assert components["tags"]["shared_terms"] == ["denim", "indigo"]
    assert components["co"]["co_reviewers"] == 12
    assert components["price"]["price_a"] == 120


def test_weights_change_ranking(client: TestClient) -> None:
    tags_only = client.get(
        "/api/products/A000000001/recommendations",
        params={"w_tags": 10, "w_co": 0, "w_price": 0},
    ).json()
    price_only = client.get(
        "/api/products/A000000001/recommendations",
        params={"w_tags": 0, "w_co": 0, "w_price": 10},
    ).json()
    assert tags_only["items"][0]["asin"] == "B000000002"
    assert price_only["items"][0]["asin"] == "C000000003"


def test_invalid_weights(client: TestClient) -> None:
    response = client.get(
        "/api/products/A000000001/recommendations",
        params={"w_tags": 0, "w_co": 0, "w_price": 0},
    )
    assert response.status_code == 422

    response = client.get(
        "/api/products/A000000001/recommendations",
        params={"w_tags": 11},
    )
    assert response.status_code == 422

    response = client.get(
        "/api/products/A000000001/recommendations",
        params={"w_tags": -1},
    )
    assert response.status_code == 422


def test_recommendations_unknown_asin(client: TestClient) -> None:
    response = client.get("/api/products/NO-SUCH-ASIN/recommendations")
    assert response.status_code == 404


def test_cold_start_fills_with_popular_items(client: TestClient) -> None:
    response = client.get(
        "/api/products/F000000006/recommendations",
        params={"limit": 4},
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body["items"]) == 4
    fallback = [item for item in body["items"] if item["source"] == "popular_fallback"]
    assert fallback
    assert all("no co-purchase neighbors" in item["note"] for item in fallback)
