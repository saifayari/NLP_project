"""Compute and store the three item-to-item similarity components."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

import joblib
import numpy as np
import pandas as pd
from scipy import sparse

from pipeline.config import Settings, get_settings

_N_COLUMNS = ["asin", "neighbor_asin", "component", "score", "evidence"]


def _flush(rows: list[dict[str, object]], directory: Path, prefix: str, index: int) -> int:
    if not rows:
        return index
    frame = pd.DataFrame.from_records(rows, columns=_N_COLUMNS)
    frame.to_parquet(directory / f"{prefix}-{index:05d}.parquet", index=False)
    rows.clear()
    return index + 1


def _top_indices(values: np.ndarray, k: int) -> np.ndarray:
    """Return indices of the k largest positive values, descending."""

    k = min(k, len(values) - 1)
    if k <= 0:
        return np.empty(0, dtype=int)
    if k < len(values):
        candidates = np.argpartition(-values, k)[:k]
    else:
        candidates = np.arange(len(values))
    candidates = candidates[values[candidates] > 0]
    return candidates[np.argsort(-values[candidates], kind="stable")]


def shrinkage_score(
    original_score: float,
    support: float,
    shrinkage_strength: float,
) -> float:
    """Apply Bayesian-style shrinkage to an association score.

    Formula::

        shrunk_score = original_score * support / (support + shrinkage_strength)

    Edge-case behaviour:

    - ``shrinkage_strength == 0`` reproduces the original score exactly.
    - ``support == 0`` with positive shrinkage strength yields ``0.0``.
    - Negative support or negative shrinkage strength raise ``ValueError``.
    - Zero shrinkage strength reproduces the original score regardless of support.
    """

    if shrinkage_strength < 0:
        raise ValueError("Shrinkage strength must be non-negative")
    if support < 0:
        raise ValueError("Support count must be non-negative")
    if shrinkage_strength == 0:
        return float(original_score)
    if support == 0:
        return 0.0
    return (
        float(original_score)
        * float(support)
        / (float(support) + float(shrinkage_strength))
    )


def content_neighbors(
    matrix: sparse.csr_matrix,
    terms: np.ndarray,
    asins: np.ndarray,
    output_dir: Path,
    *,
    k: int,
    chunk_size: int = 256,
) -> list[Path]:
    parts: list[Path] = []
    rows: list[dict[str, object]] = []
    part_index = 0
    n_items = matrix.shape[0]

    for start in range(0, n_items, chunk_size):
        end = min(start + chunk_size, n_items)
        block = (matrix[start:end] @ matrix.T).toarray()
        for local, item_index in enumerate(range(start, end)):
            scores = block[local]
            scores[item_index] = 0.0
            neighbors = _top_indices(scores, k)
            if not len(neighbors):
                continue
            products = matrix[neighbors].multiply(matrix[item_index]).tocsr()
            for row, neighbor_index in enumerate(neighbors):
                evidence_terms = products[row]
                order = np.argsort(-evidence_terms.data)[:5]
                shared = [
                    str(terms[evidence_terms.indices[i]]) for i in order
                ]
                rows.append(
                    {
                        "asin": str(asins[item_index]),
                        "neighbor_asin": str(asins[neighbor_index]),
                        "component": "tags",
                        "score": float(np.clip(scores[neighbor_index], 0.0, 1.0)),
                        "evidence": json.dumps(
                            {"shared_terms": shared}, ensure_ascii=False
                        ),
                    }
                )
            if len(rows) >= 200_000:
                part_index = _flush(rows, output_dir, "tags", part_index)
                parts.append(output_dir / f"tags-{part_index - 1:05d}.parquet")
        print(f"tags: {end:,}/{n_items:,} items")
    if rows:
        part_index = _flush(rows, output_dir, "tags", part_index)
        parts.append(output_dir / f"tags-{part_index - 1:05d}.parquet")
    return parts


def collaborative_neighbors(
    user_item: sparse.csr_matrix,
    asins: np.ndarray,
    output_dir: Path,
    *,
    k: int,
    min_co_reviewers: int,
    co_shrinkage: float = 0.0,
    chunk_size: int = 256,
) -> list[Path]:
    parts: list[Path] = []
    rows: list[dict[str, object]] = []
    part_index = 0
    n_items = user_item.shape[1]
    n_users = user_item.shape[0]
    item_counts = np.asarray(user_item.sum(axis=0)).ravel().astype(np.float64)
    item_counts[item_counts == 0] = 1.0

    for start in range(0, n_items, chunk_size):
        end = min(start + chunk_size, n_items)
        block = (user_item[:, start:end].T @ user_item).toarray()
        for local, item_index in enumerate(range(start, end)):
            counts = block[local]
            counts[item_index] = 0
            counts[counts < min_co_reviewers] = 0
            scores = counts / np.sqrt(item_counts[item_index] * item_counts)
            neighbors = _top_indices(scores, k)
            for neighbor_index in neighbors:
                co_reviewers = int(counts[neighbor_index])
                # Bayesian shrinkage: shrunk_score = original_score * n / (n + s)
                shrunk = shrinkage_score(
                    scores[neighbor_index],
                    support=float(co_reviewers),
                    shrinkage_strength=float(co_shrinkage),
                )
                lift = (
                    co_reviewers
                    * n_users
                    / (item_counts[item_index] * item_counts[neighbor_index])
                )
                rows.append(
                    {
                        "asin": str(asins[item_index]),
                        "neighbor_asin": str(asins[neighbor_index]),
                        "component": "co",
                        "score": float(np.clip(shrunk, 0.0, 1.0)),
                        "evidence": json.dumps(
                            {
                                "co_reviewers": co_reviewers,
                                "lift": round(float(lift), 3),
                                "shrinkage_s": float(co_shrinkage),
                                "original_score": float(scores[neighbor_index]),
                            }
                        ),
                    }
                )
            if len(rows) >= 200_000:
                part_index = _flush(rows, output_dir, "co", part_index)
                parts.append(output_dir / f"co-{part_index - 1:05d}.parquet")
        print(f"co: {end:,}/{n_items:,} items")
    if rows:
        part_index = _flush(rows, output_dir, "co", part_index)
        parts.append(output_dir / f"co-{part_index - 1:05d}.parquet")
    return parts


def price_neighbors(
    products: pd.DataFrame,
    output_dir: Path,
    *,
    k: int,
) -> list[Path]:
    rows: list[dict[str, object]] = []
    part_index = 0
    parts: list[Path] = []
    prices = products["price"].astype(float).to_numpy()
    asins = products["asin"].astype(str).to_numpy()

    for _, group in products.groupby("category", sort=False):
        indices = group.index.to_numpy()
        if len(indices) < 2:
            continue
        group_prices = prices[indices]
        for item_index in indices:
            price = prices[item_index]
            others = indices[indices != item_index]
            other_prices = prices[others]
            scores = 1.0 - np.abs(price - other_prices) / np.maximum(
                price, other_prices
            )
            scores = np.clip(scores, 0.0, 1.0)
            if len(scores) > k:
                candidates = np.argpartition(-scores, k)[:k]
                candidates = candidates[np.argsort(-scores[candidates], kind="stable")]
            else:
                candidates = np.argsort(-scores, kind="stable")
            for candidate in candidates:
                neighbor_index = others[candidate]
                rows.append(
                    {
                        "asin": str(asins[item_index]),
                        "neighbor_asin": str(asins[neighbor_index]),
                        "component": "price",
                        "score": float(scores[candidate]),
                        "evidence": json.dumps(
                            {
                                "price_a": round(float(price), 2),
                                "price_b": round(float(prices[neighbor_index]), 2),
                            }
                        ),
                    }
                )
            if len(rows) >= 200_000:
                part_index = _flush(rows, output_dir, "price", part_index)
                parts.append(output_dir / f"price-{part_index - 1:05d}.parquet")
    if rows:
        part_index = _flush(rows, output_dir, "price", part_index)
        parts.append(output_dir / f"price-{part_index - 1:05d}.parquet")
    print("price: complete")
    return parts


def combine_parts(parts: Iterable[Path], output: Path) -> int:
    frames = [pd.read_parquet(part) for part in parts]
    if not frames:
        pd.DataFrame(columns=_N_COLUMNS).to_parquet(output, index=False)
        return 0
    combined = pd.concat(frames, ignore_index=True)
    combined.to_parquet(output, index=False)
    return len(combined)


def main() -> None:
    settings = get_settings()
    products = pd.read_parquet(settings.processed_dir / "products.parquet")
    content = sparse.load_npz(settings.processed_dir / "tfidf_matrix.npz")
    user_item = sparse.load_npz(settings.processed_dir / "user_item_matrix.npz")
    vectorizer = joblib.load(settings.processed_dir / "tfidf_vectorizer.joblib")
    terms = vectorizer.get_feature_names_out()
    asins = products["asin"].astype(str).to_numpy()

    neighbors_dir = settings.processed_dir / "neighbor_parts"
    neighbors_dir.mkdir(parents=True, exist_ok=True)
    for old in neighbors_dir.glob("*.parquet"):
        old.unlink()

    parts = []
    parts.extend(
        content_neighbors(
            content, terms, asins, neighbors_dir, k=settings.top_neighbors
        )
    )
    parts.extend(
        collaborative_neighbors(
            user_item,
            asins,
            neighbors_dir,
            k=settings.top_neighbors,
            min_co_reviewers=settings.min_co_reviewers,
            co_shrinkage=settings.co_shrinkage,
        )
    )
    parts.extend(price_neighbors(products, neighbors_dir, k=settings.top_neighbors))
    total = combine_parts(parts, settings.processed_dir / "item_neighbors.parquet")
    print(f"Wrote {total:,} neighbor rows.")


if __name__ == "__main__":
    main()
