"""Build reusable content and collaborative features for Selvedge."""

from __future__ import annotations

import html
import json
import re

import joblib
import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer

from pipeline.config import Settings, get_settings


def load_working_set(settings: Settings) -> tuple[pd.DataFrame, pd.DataFrame]:
    products = pd.read_parquet(settings.processed_dir / "products.parquet")
    interactions = pd.read_parquet(settings.processed_dir / "interactions.parquet")
    return products, interactions


# ---------------------------------------------------------------------------
# Text cleaning (Phase 4)
# ---------------------------------------------------------------------------

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")

# Measurement key/value pairs such as "chest 40 inches", "bust: 36", "waist-32".
# Only the key/value measurement pairs are removed, so fashion attributes such
# as denim, cotton or slim fit survive the cleanup.
_MEASUREMENT_RE = re.compile(
    r"\b(?:chest|bust|waist|hips?|bra|shoe|inseam|outseam|shoulder|sleeve|pit|"
    r"height|weight|thigh|rise|length)\b"
    r"\s*[:\-]?\s*\d+(?:\.\d+)?\s*(?:inches|inch|in|cm|mm|\"|')?",
    re.IGNORECASE,
)

# Generic marketing phrases that carry no product-similarity signal.
_MARKETING_RE = re.compile(
    r"\b(?:free shipping|shipping and handling|best seller|bestseller|"
    r"amazon'?s choice|hot item|new arrival|limited time|ltd time|limited edition|"
    r"on sale|save \d+ ?%|save big|100 ?% satisfaction|satisfaction guaranteed|"
    r"customers also bought|customer favorite|buy now|order now|great gift)\b",
    re.IGNORECASE,
)

_DEFAULT_FIELD_ORDER = ("title", "description", "category", "brand")


def strip_html(text: str) -> str:
    """Remove HTML tags and decode HTML entities."""

    if not text:
        return ""
    without_tags = _HTML_TAG_RE.sub(" ", str(text))
    return html.unescape(without_tags)


def normalize_whitespace(text: str) -> str:
    """Collapse all whitespace runs into single spaces and strip edges."""

    if not text:
        return ""
    return _WHITESPACE_RE.sub(" ", text).strip()


def remove_measurement_boilerplate(text: str) -> str:
    """Remove chest/bust/waist-style measurement tables.

    Only measurement key/value pairs are removed; fashion attributes such as
    ``denim``, ``cotton`` or ``slim fit`` are preserved.
    """

    if not text:
        return ""
    return _MEASUREMENT_RE.sub(" ", text)


def remove_marketing_fluff(text: str) -> str:
    """Remove repeated generic marketing phrases."""

    if not text:
        return ""
    return _MARKETING_RE.sub(" ", text)


def clean_text(
    text: str,
    *,
    remove_measurements: bool = True,
    remove_marketing: bool = True,
) -> str:
    """Configurable text-cleaning pipeline used before TF-IDF."""

    cleaned = strip_html(text)
    if remove_measurements:
        cleaned = remove_measurement_boilerplate(cleaned)
    if remove_marketing:
        cleaned = remove_marketing_fluff(cleaned)
    return normalize_whitespace(cleaned)


def _truncate_tokens(text: str, max_tokens: int) -> str:
    if max_tokens <= 0:
        return ""
    tokens = text.split()
    return " ".join(tokens[:max_tokens])


def build_content_text(products: pd.DataFrame, settings: Settings) -> pd.Series:
    """Assemble a cleaned, field-weighted document per product.

    Field weight controls how many times a field's cleaned text is repeated in
    the document. TF-IDF term frequency (with sublinear scaling) therefore gives
    titles and categories more influence, while long descriptions are truncated
    so they cannot overwhelm the useful features.
    """

    n = len(products)
    weights = {
        name: float(settings.content_field_weights.get(name, 1.0))
        for name in _DEFAULT_FIELD_ORDER
    }
    documents: list[str] = []
    for position in range(n):
        parts: list[str] = []
        for field in settings.content_fields:
            if field not in products.columns:
                continue
            cleaned = clean_text(
                products[field].iat[position],
                remove_measurements=settings.content_remove_measurements,
                remove_marketing=settings.content_remove_marketing,
            )
            if field == "description":
                cleaned = _truncate_tokens(
                    cleaned, settings.content_max_description_tokens
                )
            weight = max(0.0, weights.get(field, 1.0))
            repeats = int(round(weight)) if weight > 0 else 0
            if cleaned and repeats > 0:
                parts.extend([cleaned] * repeats)
        documents.append(" ".join(parts))
    return pd.Series(documents, index=products.index, dtype="object")


def build_content_features(
    products: pd.DataFrame, settings: Settings
) -> tuple[sparse.csr_matrix, TfidfVectorizer]:
    """TF-IDF over cleaned, field-weighted text (1- and 2-grams)."""

    text = build_content_text(products, settings)
    vectorizer = TfidfVectorizer(
        ngram_range=(1, max(1, int(settings.content_ngram_max))),
        stop_words="english",
        min_df=max(1, int(settings.content_min_df)),
        max_features=int(settings.content_max_features),
        sublinear_tf=True,
        dtype=np.float32,
    )
    if len(text) == 0 or not any(document.strip() for document in text):
        # No usable text at all: return an empty matrix instead of raising.
        matrix = sparse.csr_matrix((len(text), 0), dtype=np.float32)
        return matrix, vectorizer
    matrix = vectorizer.fit_transform(text).tocsr()
    sparse.save_npz(settings.processed_dir / "tfidf_matrix.npz", matrix)
    joblib.dump(vectorizer, settings.processed_dir / "tfidf_vectorizer.joblib")
    return matrix, vectorizer


def build_interaction_matrix(
    products: pd.DataFrame, interactions: pd.DataFrame, settings: Settings
) -> sparse.csr_matrix:
    """Binary user x item matrix aligned to the product order."""

    item_index = {asin: index for index, asin in enumerate(products["asin"])}
    interactions = interactions[interactions["asin"].isin(item_index)].copy()
    user_codes, users = pd.factorize(interactions["user_id"], sort=True)
    item_codes = interactions["asin"].map(item_index).to_numpy()
    matrix = sparse.csr_matrix(
        (np.ones(len(interactions), dtype=np.float32), (user_codes, item_codes)),
        shape=(len(users), len(products)),
    )
    matrix.data[:] = 1.0
    sparse.save_npz(settings.processed_dir / "user_item_matrix.npz", matrix)
    pd.Series(users, name="user_id").to_frame().to_parquet(
        settings.processed_dir / "users.parquet", index=False
    )
    return matrix


def feature_summary(
    matrix: sparse.csr_matrix, interactions_matrix: sparse.csr_matrix
) -> dict[str, object]:
    return {
        "items": int(matrix.shape[0]),
        "tfidf_vocabulary": int(matrix.shape[1]),
        "tfidf_nonzero": int(matrix.nnz),
        "users": int(interactions_matrix.shape[0]),
        "interactions": int(interactions_matrix.nnz),
        "density": float(
            interactions_matrix.nnz
            / (interactions_matrix.shape[0] * interactions_matrix.shape[1])
        ),
    }


def main() -> None:
    settings = get_settings()
    settings.processed_dir.mkdir(parents=True, exist_ok=True)
    products, interactions = load_working_set(settings)
    content, _ = build_content_features(products, settings)
    collaborative = build_interaction_matrix(products, interactions, settings)
    summary = feature_summary(content, collaborative)
    (settings.processed_dir / "feature_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
