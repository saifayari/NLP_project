"""Build reusable content and collaborative features for Selvedge."""

from __future__ import annotations

import json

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


def build_content_features(
    products: pd.DataFrame, settings: Settings
) -> tuple[sparse.csr_matrix, TfidfVectorizer]:
    """TF-IDF over title + brand + category + description (1- and 2-grams)."""

    text = (
        products["title"].fillna("")
        + " "
        + products["brand"].fillna("")
        + " "
        + products["category"].fillna("")
        + " "
        + products["description"].fillna("")
    )
    vectorizer = TfidfVectorizer(
        ngram_range=(1, 2),
        stop_words="english",
        min_df=2,
        max_features=200_000,
        sublinear_tf=True,
        dtype=np.float32,
    )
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
