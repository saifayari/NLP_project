from __future__ import annotations

import tempfile
from types import SimpleNamespace

import pandas as pd
import pytest

from pipeline.features import (
    build_content_features,
    build_content_text,
    clean_text,
    normalize_whitespace,
    remove_measurement_boilerplate,
    remove_marketing_fluff,
    strip_html,
)


def make_settings(tmp_path=None, **overrides):
    base = dict(
        processed_dir=tmp_path or tempfile.mkdtemp(),
        content_fields=["title", "description", "category", "brand"],
        content_field_weights={
            "title": 3.0,
            "category": 2.0,
            "description": 1.0,
            "brand": 1.0,
        },
        content_remove_measurements=True,
        content_remove_marketing=True,
        content_max_description_tokens=60,
        content_min_df=1,
        content_max_features=200_000,
        content_ngram_max=2,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


class TestCleaning:
    def test_html_removal(self):
        assert "<p>" not in clean_text("<p>Denim jacket</p>")
        assert "<b>" not in clean_text("<b>Wool</b> coat")
        assert "Denim jacket" in clean_text("<p>Denim jacket</p>")

    def test_html_entity_decoding(self):
        assert "&" in strip_html("Denim &amp; Cotton")
        assert "&#39;" not in strip_html("It&#39;s a coat")

    def test_whitespace_normalization(self):
        assert normalize_whitespace("  a   b \n c\t") == "a b c"
        assert clean_text("  denim    jacket  ") == "denim jacket"

    def test_measurement_cleanup(self):
        cleaned = clean_text("Dress chest 40 inches bust 36 cm waist-32")
        assert "chest" not in cleaned.lower()
        assert "40 inches" not in cleaned
        assert "Dress" in cleaned

    def test_measurement_cleanup_preserves_inches_word(self):
        assert remove_measurement_boilerplate("chest 40 inches").strip() == ""

    def test_preserves_useful_fashion_terms(self):
        text = clean_text(
            "Slim fit denim cotton wool oversized vintage casual formal "
            "waterproof leather silk"
        ).lower()
        for term in [
            "slim",
            "fit",
            "denim",
            "cotton",
            "wool",
            "oversized",
            "vintage",
            "casual",
            "formal",
            "waterproof",
            "leather",
            "silk",
        ]:
            assert term in text

    def test_marketing_fluff_removed(self):
        cleaned = remove_marketing_fluff(
            "Great coat FREE SHIPPING best seller buy now"
        )
        assert "free shipping" not in cleaned.lower()
        assert "best seller" not in cleaned.lower()
        assert "Great coat" in cleaned

    def test_missing_and_empty_text(self):
        assert clean_text("") == ""
        assert clean_text("   ") == ""
        assert clean_text(None) == ""

    def test_measurements_configurable(self):
        raw = "Dress chest 40 inches"
        assert "chest" not in clean_text(raw, remove_measurements=True).lower()
        assert "chest" in clean_text(raw, remove_measurements=False).lower()


class TestContentText:
    def test_missing_description_handled(self):
        products = pd.DataFrame(
            {
                "asin": ["A"],
                "title": ["Denim Jacket"],
                "description": [None],
                "category": [""],
                "brand": [""],
            }
        )
        text = build_content_text(products, make_settings()).iloc[0]
        assert "Denim Jacket" in text

    def test_field_weighting_repeats_title(self):
        products = pd.DataFrame(
            {
                "asin": ["A"],
                "title": ["denim jacket"],
                "description": [""],
                "category": [""],
                "brand": [""],
            }
        )
        settings = make_settings(
            content_fields=["title"], content_field_weights={"title": 3.0}
        )
        text = build_content_text(products, settings).iloc[0]
        assert text.count("denim jacket") == 3

    def test_description_truncation(self):
        long_description = " ".join(["word"] * 100)
        products = pd.DataFrame(
            {
                "asin": ["A"],
                "title": ["Coat"],
                "description": [long_description],
                "category": [""],
                "brand": [""],
            }
        )
        settings = make_settings(
            content_fields=["description"], content_max_description_tokens=5
        )
        text = build_content_text(products, settings).iloc[0]
        assert len(text.split()) == 5


def shared_products():
    return pd.DataFrame(
        {
            "asin": ["A", "B", "C", "D"],
            "title": [
                "Denim Jacket",
                "Denim Coat",
                "Wool Jacket",
                "Wool Coat",
            ],
            "description": [
                "waterproof shell free shipping",
                "waterproof lining free shipping",
                "waterproof shell free shipping",
                "waterproof lining free shipping",
            ],
            "category": ["Jackets", "Coats", "Jackets", "Coats"],
            "brand": ["BrandA", "BrandA", "BrandB", "BrandB"],
        }
    )


class TestFeatureMatrix:
    def test_deterministic_vocabulary(self, tmp_path):
        products = shared_products()
        settings = make_settings(tmp_path)
        matrix_one, vectorizer_one = build_content_features(products, settings)
        matrix_two, vectorizer_two = build_content_features(products, settings)
        assert list(vectorizer_one.get_feature_names_out()) == list(
            vectorizer_two.get_feature_names_out()
        )
        assert (matrix_one != matrix_two).nnz == 0

    def test_title_only_ignores_description_terms(self, tmp_path):
        products = shared_products()
        settings = make_settings(tmp_path, content_fields=["title"])
        _, vectorizer = build_content_features(products, settings)
        vocabulary = set(vectorizer.get_feature_names_out())
        assert "jacket" in vocabulary
        # Description-only terms are absent from a title-only vocabulary.
        assert "waterproof" not in vocabulary
        assert "shipping" not in vocabulary

    def test_title_plus_description_includes_description_terms(self, tmp_path):
        products = shared_products()
        settings = make_settings(
            tmp_path, content_fields=["title", "description"]
        )
        _, vectorizer = build_content_features(products, settings)
        vocabulary = set(vectorizer.get_feature_names_out())
        assert "waterproof" in vocabulary
        assert "jacket" in vocabulary

    def test_measurements_absent_from_vocabulary(self, tmp_path):
        products = pd.DataFrame(
            {
                "asin": ["A", "B"],
                "title": ["Denim Jacket", "Denim Jacket"],
                "description": [
                    "chest 40 inches bust 36 cm",
                    "chest 38 inches bust 34 cm",
                ],
                "category": ["Jackets", "Jackets"],
                "brand": ["", ""],
            }
        )
        settings = make_settings(tmp_path)
        _, vectorizer = build_content_features(products, settings)
        vocabulary = set(vectorizer.get_feature_names_out())
        assert "inches" not in vocabulary
        assert "chest" not in vocabulary
        assert "jacket" in vocabulary

    def test_weighted_title_outweighs_description(self, tmp_path):
        products = pd.DataFrame(
            {
                "asin": ["A", "B"],
                "title": ["denim jacket", "denim pants"],
                "description": ["cotton shirt", "cotton shirt"],
                "category": ["", ""],
                "brand": ["", ""],
            }
        )
        settings = make_settings(
            tmp_path,
            content_fields=["title", "description"],
            content_field_weights={"title": 5.0, "description": 1.0},
        )
        matrix, vectorizer = build_content_features(products, settings)
        index = vectorizer.vocabulary_
        # In item A, the title term "denim" is repeated (weight 5) and must
        # out-weigh the description term "cotton".
        assert "denim" in index
        assert "cotton" in index
        assert matrix[0, index["denim"]] > matrix[0, index["cotton"]]

    def test_empty_products_dataframe(self, tmp_path):
        products = pd.DataFrame(
            {"asin": [], "title": [], "description": [], "category": [], "brand": []}
        )
        matrix, _ = build_content_features(products, make_settings(tmp_path))
        assert matrix.shape[0] == 0
