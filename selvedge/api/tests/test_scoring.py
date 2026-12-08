from __future__ import annotations

import pytest

from app.scoring import (
    Component,
    MergedItem,
    Weights,
    merge_neighbor_rows,
    rank_items,
)


def test_weights_validate_range() -> None:
    with pytest.raises(ValueError):
        Weights(tags=-1, co=1, price=1)
    with pytest.raises(ValueError):
        Weights(tags=11, co=1, price=1)


def test_weighted_sum_uses_denominator() -> None:
    item = MergedItem(
        asin="B",
        components={
            "tags": Component(0.5),
            "co": Component(0.5),
            "price": Component(0.5),
        },
    )
    assert item.score(Weights(tags=5, co=4, price=2)) == pytest.approx(0.5)


def test_missing_component_scores_zero() -> None:
    item = MergedItem(asin="B", components={"tags": Component(1.0)})
    # co and price are missing from the dict: they contribute zero.
    item.components.setdefault("co", Component())
    item.components.setdefault("price", Component())
    assert item.score(Weights(tags=1, co=1, price=1)) == pytest.approx(1 / 3)


def test_all_zero_weights_rejected() -> None:
    item = MergedItem(asin="B")
    with pytest.raises(ValueError):
        item.score(Weights(tags=0, co=0, price=0))
    with pytest.raises(ValueError):
        rank_items([item], Weights(0, 0, 0), limit=4, seed_asin="A", has_co_neighbors=True)


def test_merge_keeps_evidence_and_latest_component() -> None:
    merged = merge_neighbor_rows(
        [
            {
                "neighbor_asin": "B",
                "component": "tags",
                "score": 0.25,
                "evidence": {"shared_terms": ["denim"]},
            },
            {
                "neighbor_asin": "B",
                "component": "co",
                "score": 0.5,
                "evidence": {"co_reviewers": 3},
            },
        ]
    )
    assert merged["B"].components["tags"].score == 0.25
    assert merged["B"].components["co"].evidence["co_reviewers"] == 3
    assert merged["B"].components["price"].score == 0


def test_rank_excludes_seed_and_is_deterministic() -> None:
    items = [MergedItem(asin=asin) for asin in ("A", "B", "C")]
    for item in items:
        item.components["tags"] = Component(0.5)
    ranked = rank_items(
        items,
        Weights(1, 0, 0),
        limit=4,
        seed_asin="A",
        has_co_neighbors=False,
    )
    assert [item.asin for item, _ in ranked] == ["B", "C"]


def test_cold_start_ignores_co_weight() -> None:
    item = MergedItem(
        asin="B",
        components={
            "tags": Component(0.8),
            "co": Component(0.0),
            "price": Component(0.2),
        },
    )
    score = item.score(Weights(tags=1, co=9, price=1), {"tags", "price"})
    assert score == pytest.approx(0.5)
