"""Clean the Amazon files and build the bounded Selvedge working set.

The metadata pass keeps the most-reviewed valid products (4x the configured
subset so that 5-core filtering has room to remove some). The review pass then
keeps only interactions for those candidate products.
"""

from __future__ import annotations

import argparse
import gzip
import heapq
import html
import json
import re
from collections import Counter
from pathlib import Path
from typing import IO, ContextManager

import numpy as np
import pandas as pd

from pipeline.config import Settings, get_settings

_HTML_TAG = re.compile(r"<[^>]+>")
_WHITESPACE = re.compile(r"\s+")
_PARENT_ASIN = re.compile(r'"parent_asin"\s*:\s*"([^"]+)"')
_REVIEW_COLUMNS = ["user_id", "asin", "rating", "timestamp", "helpful_vote"]


def open_text(path: Path) -> ContextManager[IO[str]]:
    if path.suffix == ".gz":
        return gzip.open(path, "rt", encoding="utf-8")
    return path.open("r", encoding="utf-8")


def clean_text(value: object | None) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        value = " ".join(str(part) for part in value)
    text = html.unescape(str(value))
    text = _HTML_TAG.sub(" ", text)
    return _WHITESPACE.sub(" ", text).strip()


def parse_price(value: object | None) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        price = float(value)
    else:
        match = re.search(r"\d+(?:\.\d+)?", str(value).replace(",", ""))
        if not match:
            return None
        price = float(match.group())
    return price if price > 0 else None


def pick_image(images: object | None) -> str | None:
    if not isinstance(images, list) or not images:
        return None
    preferred = [image for image in images if isinstance(image, dict) and image.get("variant") == "MAIN"]
    candidates = preferred or [image for image in images if isinstance(image, dict)]
    for image in candidates:
        for key in ("large", "hi_res", "thumb"):
            url = image.get(key)
            if isinstance(url, str) and url.startswith("http"):
                return url
    return None


def normalize_metadata(record: dict[str, object]) -> dict[str, object] | None:
    asin = str(record.get("parent_asin") or record.get("asin") or "").strip()
    title = clean_text(record.get("title"))
    price = parse_price(record.get("price"))
    image_url = pick_image(record.get("images"))
    if not asin or not title or price is None or image_url is None:
        return None

    categories = record.get("categories")
    category = ""
    if isinstance(categories, list) and categories:
        category = clean_text(categories[-1])
    if not category:
        category = clean_text(record.get("main_category")) or "Unknown"

    return {
        "asin": asin,
        "title": title,
        "brand": clean_text(record.get("store")),
        "category": category,
        "price": price,
        "image_url": image_url,
        "description": clean_text(record.get("description")),
        "rating_number": int(record.get("rating_number") or 0),
    }


def select_products(settings: Settings) -> Path:
    """Keep the most-reviewed valid metadata records with a min-heap."""

    metadata_path = settings.raw_dir / settings.metadata_filename
    candidate_size = settings.subset_size * 4
    heap: list[tuple[int, str, dict[str, object]]] = []
    seen: set[str] = set()
    stats: Counter[str] = Counter()
    reasons: Counter[str] = Counter()

    with open_text(metadata_path) as handle:
        for line in handle:
            stats["metadata_rows"] += 1
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                stats["bad_json"] += 1
                continue

            asin = str(record.get("parent_asin") or record.get("asin") or "")
            if not asin:
                reasons["missing_asin"] += 1
                continue
            if asin in seen:
                stats["duplicate_asin"] += 1
                continue
            if not clean_text(record.get("title")):
                reasons["missing_title"] += 1
                continue
            if parse_price(record.get("price")) is None:
                reasons["missing_price"] += 1
                continue
            if pick_image(record.get("images")) is None:
                reasons["missing_image"] += 1
                continue

            product = normalize_metadata(record)
            if product is None:
                reasons["invalid_record"] += 1
                continue

            seen.add(asin)
            stats["valid_products"] += 1
            key = (int(product["rating_number"]), str(product["asin"]))
            if len(heap) < candidate_size:
                heapq.heappush(heap, (key[0], key[1], product))
            elif key > (heap[0][0], heap[0][1]):
                heapq.heapreplace(heap, (key[0], key[1], product))

    products = pd.DataFrame([entry[2] for entry in heap])
    products = products.sort_values(
        ["rating_number", "asin"], ascending=[False, True]
    ).reset_index(drop=True)
    settings.interim_dir.mkdir(parents=True, exist_ok=True)
    output = settings.interim_dir / "products_candidates.parquet"
    products.to_parquet(output, index=False)

    summary = {
        **stats,
        **{f"dropped_{key}": value for key, value in reasons.items()},
        "selected_candidates": len(products),
    }
    (settings.interim_dir / "metadata_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print("Metadata summary:", json.dumps(summary))
    print(f"Wrote {len(products):,} candidate products to {output}")
    return output


def load_candidate_interactions(settings: Settings, products: pd.DataFrame) -> Path:
    """Stream the full review JSONL and retain only candidate-item reviews."""

    reviews_path = settings.raw_dir / settings.reviews_filename
    candidate_asins = set(products["asin"].astype(str))
    rows: list[dict[str, object]] = []
    parts: list[Path] = []
    stats: Counter[str] = Counter()
    part_dir = settings.interim_dir / "interaction_parts"
    part_dir.mkdir(parents=True, exist_ok=True)

    def flush() -> None:
        if not rows:
            return
        part = part_dir / f"part-{len(parts):05d}.parquet"
        pd.DataFrame.from_records(rows, columns=_REVIEW_COLUMNS).to_parquet(
            part, index=False
        )
        parts.append(part)
        rows.clear()

    with open_text(reviews_path) as handle:
        for line in handle:
            stats["review_rows"] += 1
            match = _PARENT_ASIN.search(line)
            if match is None or match.group(1) not in candidate_asins:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                stats["bad_json"] += 1
                continue
            parent = str(record.get("parent_asin") or "")
            user = str(record.get("user_id") or "")
            if not parent or not user:
                continue
            rows.append(
                {
                    "user_id": user,
                    "asin": parent,
                    "rating": float(record.get("rating") or 0),
                    "timestamp": int(record.get("timestamp") or 0),
                    "helpful_vote": int(record.get("helpful_vote") or 0),
                }
            )
            stats["kept_reviews"] += 1
            if len(rows) >= 500_000:
                flush()
    flush()

    frames = [pd.read_parquet(part) for part in parts]
    interactions = (
        pd.concat(frames, ignore_index=True)
        if frames
        else pd.DataFrame(columns=_REVIEW_COLUMNS)
    )
    interactions = interactions.sort_values("timestamp").drop_duplicates(
        ["user_id", "asin"], keep="last"
    )
    output = settings.interim_dir / "interactions_candidates.parquet"
    interactions.to_parquet(output, index=False)

    summary = {
        **stats,
        "unique_interactions": len(interactions),
        "users": interactions["user_id"].nunique(),
        "items": interactions["asin"].nunique(),
    }
    (settings.interim_dir / "review_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print("Review summary:", json.dumps(summary))
    print(f"Wrote {len(interactions):,} interactions to {output}")
    return output


def apply_k_core(
    interactions: pd.DataFrame,
    *,
    min_user_reviews: int,
    min_item_reviews: int,
) -> pd.DataFrame:
    """Iteratively keep users and items with at least k interactions."""

    frame = interactions
    if not isinstance(frame["user_id"].dtype, pd.CategoricalDtype):
        frame["user_id"] = frame["user_id"].astype("category")
    if not isinstance(frame["asin"].dtype, pd.CategoricalDtype):
        frame["asin"] = frame["asin"].astype("category")

    for _ in range(20):
        user_codes = frame["user_id"].cat.codes.to_numpy()
        item_codes = frame["asin"].cat.codes.to_numpy()
        user_counts = np.bincount(user_codes)
        item_counts = np.bincount(item_codes)
        keep = (user_counts[user_codes] >= min_user_reviews) & (
            item_counts[item_codes] >= min_item_reviews
        )
        if bool(keep.all()):
            return frame
        frame = frame.loc[keep]
    raise RuntimeError("5-core filtering did not converge")


def select_working_set(
    settings: Settings,
    *,
    stable_interactions: Path | None = None,
) -> dict[str, object]:
    """Apply 5-core filtering and keep the configured number of items."""

    products = pd.read_parquet(settings.interim_dir / "products_candidates.parquet")
    if stable_interactions is not None and stable_interactions.exists():
        interactions = pd.read_parquet(stable_interactions)
        print(f"Reusing 5-core interactions from {stable_interactions}.")
    else:
        interactions = pd.read_parquet(
            settings.interim_dir / "interactions_candidates.parquet",
            columns=["user_id", "asin", "timestamp"],
        )
        interactions = apply_k_core(
            interactions,
            min_user_reviews=settings.min_user_reviews,
            min_item_reviews=settings.min_item_reviews,
        )

    item_counts = interactions["asin"].value_counts()
    selected = list(item_counts.head(settings.subset_size).index)
    if (
        settings.replacement_asin
        and settings.replacement_asin in item_counts.index
        and settings.replacement_asin not in selected
    ):
        selected[-1] = settings.replacement_asin

    selected_set = set(selected)
    subset = interactions[interactions["asin"].isin(selected_set)]
    subset = apply_k_core(
        subset,
        min_user_reviews=settings.min_user_reviews,
        min_item_reviews=settings.min_item_reviews,
    )

    final_items = set(subset["asin"].unique())
    if len(final_items) < settings.subset_size:
        print(
            f"Warning: only {len(final_items):,} items survived the second "
            f"5-core pass (target {settings.subset_size:,})."
        )

    final_products = products[products["asin"].isin(final_items)].copy()
    final_interactions = subset.loc[
        :, ["user_id", "asin", "timestamp"]
    ].copy()
    final_interactions["user_id"] = final_interactions["user_id"].astype(str)
    final_interactions["asin"] = final_interactions["asin"].astype(str)
    final_interactions = final_interactions.sort_values(
        ["timestamp", "user_id", "asin"]
    ).reset_index(drop=True)

    settings.processed_dir.mkdir(parents=True, exist_ok=True)
    final_products.to_parquet(
        settings.processed_dir / "products.parquet", index=False
    )
    final_interactions.to_parquet(
        settings.processed_dir / "interactions.parquet", index=False
    )

    users = int(final_interactions["user_id"].nunique())
    items = int(final_interactions["asin"].nunique())
    n_interactions = int(len(final_interactions))
    possible = users * items
    summary: dict[str, object] = {
        "candidate_products": int(len(products)),
        "target_asin": settings.target_asin,
        "target_asin_present_2023": bool(
            (products["asin"] == settings.target_asin).any()
        ),
        "replacement_asin": settings.replacement_asin,
        "replacement_present": bool(
            (final_products["asin"] == settings.replacement_asin).any()
        ),
        "users": users,
        "items": items,
        "interactions": n_interactions,
        "possible_user_item_pairs": possible,
        "sparsity": float(1 - n_interactions / possible) if possible else 1.0,
        "categories": int(final_products["category"].nunique()),
        "median_price": float(final_products["price"].median()),
    }
    (settings.processed_dir / "data_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print("Working set summary:", json.dumps(summary))
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the Selvedge working set")
    parser.add_argument("--select-only", action="store_true")
    parser.add_argument(
        "--stable",
        type=Path,
        default=None,
        help="Optional cached 5-core interactions parquet.",
    )
    args = parser.parse_args()

    settings = get_settings()
    if args.select_only:
        select_working_set(settings, stable_interactions=args.stable)
        return

    products_path = select_products(settings)
    products = pd.read_parquet(products_path)
    load_candidate_interactions(settings, products)
    select_working_set(settings)


if __name__ == "__main__":
    main()
