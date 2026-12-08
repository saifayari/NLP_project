"""Pure scoring logic shared by the API and its tests.

No explanation text is produced independently from the numbers: every returned
component carries the score and the evidence used to compute it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping


@dataclass(frozen=True)
class Weights:
    tags: float
    co: float
    price: float

    def __post_init__(self) -> None:
        if any(value < 0 or value > 10 for value in (self.tags, self.co, self.price)):
            raise ValueError("weights must be between 0 and 10")

    @property
    def total(self) -> float:
        return self.tags + self.co + self.price


@dataclass
class Component:
    score: float = 0.0
    evidence: dict[str, Any] = field(default_factory=dict)


@dataclass
class MergedItem:
    asin: str
    components: dict[str, Component] = field(
        default_factory=lambda: {
            "tags": Component(),
            "co": Component(),
            "price": Component(),
        }
    )

    def score(self, weights: Weights, available: set[str] | None = None) -> float:
        if weights.total <= 0:
            raise ValueError("at least one weight must be greater than zero")
        active = available or {"tags", "co", "price"}
        numerator = 0.0
        denominator = 0.0
        for name, weight in (
            ("tags", weights.tags),
            ("co", weights.co),
            ("price", weights.price),
        ):
            if name not in active:
                continue
            denominator += weight
            numerator += weight * self.components[name].score
        if denominator <= 0:
            return 0.0
        return max(0.0, min(1.0, numerator / denominator))


def merge_neighbor_rows(
    rows: Iterable[Mapping[str, Any]],
) -> dict[str, MergedItem]:
    """Merge one row per (neighbor, component) into one item per neighbor."""

    merged: dict[str, MergedItem] = {}
    for row in rows:
        neighbor = str(row["neighbor_asin"])
        item = merged.setdefault(neighbor, MergedItem(asin=neighbor))
        component = str(row["component"])
        if component not in item.components:
            continue
        item.components[component] = Component(
            score=max(0.0, min(1.0, float(row["score"]))),
            evidence=dict(row.get("evidence") or {}),
        )
    return merged


def rank_items(
    items: Iterable[MergedItem],
    weights: Weights,
    *,
    limit: int,
    seed_asin: str,
    has_co_neighbors: bool,
) -> list[tuple[MergedItem, float]]:
    """Apply the user's weights and sort descending, with stable tie-breaks."""

    if weights.total <= 0:
        raise ValueError("at least one weight must be greater than zero")
    available = {"tags", "price"} if not has_co_neighbors else {"tags", "co", "price"}
    ranked = [
        (item, item.score(weights, available))
        for item in items
        if item.asin != seed_asin
    ]
    ranked.sort(key=lambda pair: (-pair[1], pair[0].asin))
    return ranked[:limit]
