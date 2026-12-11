# Selvedge Recommendation Improvements Analysis

## Executive Summary

The historical baseline is preserved unchanged: **co-purchase alone remains the strongest signal**
(HR@10 = 0.0296, NDCG@10 = 0.0159 on the 10,000-user temporal leave-one-out sample).

This iteration made three evidence-backed changes:

1. **Fixed two shrinkage bugs** (a `NameError` on `settings.co_shrinkage` and a wrong
   zero-support edge case) and verified the full persistence path.
2. **Measured the shrinkage × minimum-co-reviewer grid.** Shrinkage did **not** improve
   HR@10 or NDCG@10 at any tested strength, and it reduced coverage while increasing
   popularity. The `co_shrinkage = 0.0` default is therefore kept.
3. **Rebuilt the TF-IDF preprocessing and feature configuration.** Content-only HR@10 rose
   from 0.0145 to 0.0164 (+13.1 %) and NDCG@10 from 0.00720 to 0.00807 (+12.1 %). Every
   tested blend improved, including the served default 1/8/1 (HR@10 0.0212 → 0.0216,
   NDCG@10 0.01132 → 0.01191). These are measured results, not estimates.

The hybrid model still does not beat co-purchase alone; the recommendation from the
original analysis (optimise the co-purchase signal) still stands.

---

## 1. Historical Baseline Analysis (preserved)

### Original Evaluation (10,000 users, temporal LOO split)

| Model | HR@10 | NDCG@10 | Coverage | Avg. Popularity |
|---|---:|---:|---:|---:|
| co-only | **0.0296** | **0.0159** | 0.761 | 574.9 |
| blend 1/8/1 | 0.0212 | 0.0113 | 0.761 | 347.3 |
| blend 5/4/2 | 0.0144 | 0.0074 | 0.747 | 273.1 |
| content-only | 0.0145 | 0.0072 | 0.731 | 266.7 |

**co-only is 2.05x better than the hybrid 5/4/2 and 2.05x better than content-only.**

### Why the hybrid underperformed (original root-cause analysis)

| Issue | Evidence | Impact |
|---|---|---|
| **Content noise** | TF-IDF latches onto sizing boilerplate ("length 40", "chest", "shoulder 15") rather than product type | Dilutes co-purchase signal |
| **Price constraint** | Within-category only; many items have no price neighbor | Limited coverage benefit |
| **Score normalization** | C_ij / sqrt(n_i n_j) may be too aggressive for sparse data | Reduces signal for common items |
| **min_co_reviewers threshold** | Higher threshold = fewer but stronger signals | Changes neighbour graph density |
| **Same-brand bias** | Content returns always same-brand items; co-purchase same-brand also dominant | Reduces diversity without accuracy gain |

> Historical estimates in `docs/RECOMMENDATION_EXPERIMENTS.md` were derived from a much
> smaller pair sample. The full-scale measurements in section 4 supersede them.

---

## 2. What Was Broken

### 2.1 Wrong zero-support edge case

The standalone script returned the **original score** when support was zero, even with a
positive shrinkage strength. The correct behaviour is `0.0`:

```
shrunk_score = original_score * support / (support + shrinkage_strength)
0.8 * 0 / (0 + 5) = 0.0      # was incorrectly 0.8
```

### 2.2 `NameError` in the real pipeline

`pipeline/similarities.py::collaborative_neighbors` read `settings.co_shrinkage` even
though `settings` was not in scope (the value is passed as the `co_shrinkage`
parameter). Any run with a non-zero shrinkage would have crashed. The neighbour build
could not proceed.

### 2.3 No input validation

Negative support or negative shrinkage strength were silently accepted.

---

## 3. Shrinkage: Implementation and Integration

### 3.1 The reusable function

`pipeline/similarities.py::shrinkage_score(original_score, support, shrinkage_strength)`

| Case | Behaviour |
|---|---|
| `strength == 0` | returns the original score exactly |
| `support == 0`, `strength > 0` | returns `0.0` (no division by zero) |
| negative support | raises `ValueError` |
| negative strength | raises `ValueError` |
| normal | `original * support / (support + strength)`, returned as `float` |

Verified specification table (unit-tested):

| Original | Support | Strength | Result |
|---:|---:|---:|---:|
| 0.8 | 3 | 0 | 0.8000 |
| 0.8 | 3 | 5 | 0.3000 |
| 0.8 | 10 | 5 | 0.5333 |
| 0.8 | 20 | 5 | 0.6400 |
| 0.8 | 0 | 5 | 0.0000 |
| 0.8 | 3 | 10 | 0.1846 |

### 3.2 Pipeline stages and code locations

| # | Stage | Code location | What happens |
|---|---|---|---|
| 1 | Co-reviewer relationship generation | `pipeline/similarities.py::collaborative_neighbors` — `block = (user_item[:, start:end].T @ user_item).toarray()` | Raw co-review counts `C_ij` from the binary user×item matrix |
| 2 | Common-reviewer support | same function — `counts = block[local]` | `support = C_ij` |
| 3 | Original similarity | `scores = counts / np.sqrt(item_counts[i] * item_counts[j])` | cosine form `C_ij / sqrt(n_i n_j)` |
| 4 | Minimum-support filtering | `counts[counts < min_co_reviewers] = 0` | Filters **pairs** (not users) before scoring |
| 5 | Shrinkage application | `shrunk = shrinkage_score(scores[j], support=float(co_reviewers), shrinkage_strength=float(co_shrinkage))` | Applied **exactly once** |
| 6 | Serialization | row dict → parquet parts → `combine_parts` → `item_neighbors.parquet` | `score` = shrunk score; `evidence` = `{co_reviewers, lift, shrinkage_s, original_score}` |
| 7 | PostgreSQL load | `pipeline/load_db.py::_copy_neighbors` (`COPY item_neighbors`) | Persists `score` and `evidence` |
| 8 | API retrieval | `api/app/routes/products.py` (select `ItemNeighbor`) → `api/app/scoring.py::merge_neighbor_rows` | Reads the stored score as-is |
| 9 | Final ranking | `api/app/scoring.py::MergedItem.score(weights)` → `rank_items` | Weighted blend of components |

### 3.3 Integration guarantees

- **Support actually passed:** `support=float(co_reviewers)` comes from the same filtered count vector used for the original score.
- **Applied exactly once:** the API never re-applies shrinkage; it only blends the stored component scores. Rerunning the pipeline recomputes from raw counts, so there is no accumulation.
- **Original score preserved:** the unshrunk cosine is stored in `evidence.original_score` alongside `co_reviewers`, `lift` and `shrinkage_s`.
- **Persisted adjusted score:** `item_neighbors.score` holds the clipped shrunk value.
- **`co_shrinkage = 0` reproduces original behaviour:** `shrinkage_score` returns the input unchanged.
- **`min_co_reviewers` filters the right relationships:** pairs whose common-reviewer count is below the threshold are zeroed before scoring/top-k.
- **Top-k selection uses the unshrunk score**, then shrinkage re-weights the selected neighbours. Shrinkage therefore changes ranking *within* the selected set but does not re-select neighbours. This is a documented design detail.

---

## 4. Shrinkage × min_co Experiments (measured)

**Methodology** (`data/experiments_shrinkage_grid.py`): temporal leave-one-out split,
10,000 sampled users (seed 42), top-10 ranking by co-purchase score, 20,000-item catalog,
identical data and ranking for every configuration. The unfiltered/no-shrinkage row
reproduces the historical baseline **exactly** (HR 0.0296, NDCG 0.0159, coverage 0.76115,
popularity 574.94), which validates the harness.

| Configuration | HR@10 | NDCG@10 | Coverage | Avg. pop. | Retained pairs | Top-50 rows | Avg. support | Users < 10 recs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| unfiltered, s=0 | **0.0296** | **0.0159** | 0.7611 | 574.94 | 24,944,892 | 1,000,000 | 1.247 | 0 |
| min_co=3, s=0 | 0.0289 | 0.0158 | 0.6460 | 663.88 | 1,081,284 | 395,321 | 4.331 | 0 |
| min_co=3, s=5 | 0.0291 | 0.0158 | 0.5551 | 790.12 | 1,081,284 | 395,321 | 4.331 | 0 |
| min_co=3, s=10 | 0.0287 | 0.0155 | 0.5317 | 839.35 | 1,081,284 | 395,321 | 4.331 | 0 |
| min_co=3, s=20 | 0.0285 | 0.0154 | 0.5111 | 888.14 | 1,081,284 | 395,321 | 4.331 | 0 |
| min_co=3, s=50 | 0.0289 | 0.0154 | 0.4945 | 942.79 | 1,081,284 | 395,321 | 4.331 | 0 |
| min_co=5, s=0 | 0.0288 | 0.0157 | 0.4812 | 737.02 | 258,490 | 135,989 | 7.726 | 0 |
| min_co=5, s=5 | 0.0290 | 0.0156 | 0.4517 | 827.75 | 258,490 | 135,989 | 7.726 | 0 |
| min_co=5, s=10 | **0.0292** | 0.0156 | 0.4379 | 873.07 | 258,490 | 135,989 | 7.726 | 0 |
| min_co=5, s=20 | 0.0285 | 0.0153 | 0.4250 | 921.19 | 258,490 | 135,989 | 7.726 | 0 |
| min_co=5, s=50 | 0.0288 | 0.0154 | 0.4147 | 972.45 | 258,490 | 135,989 | 7.726 | 0 |
| min_co=10, s=0 | 0.0256 | 0.0140 | 0.2343 | 872.68 | 43,780 | 33,254 | 15.916 | 0 |
| min_co=10, s=5 | 0.0249 | 0.0137 | 0.2309 | 917.84 | 43,780 | 33,254 | 15.916 | 0 |
| min_co=10, s=10 | 0.0244 | 0.0135 | 0.2286 | 945.43 | 43,780 | 33,254 | 15.916 | 0 |
| min_co=10, s=20 | 0.0241 | 0.0134 | 0.2266 | 976.18 | 43,780 | 33,254 | 15.916 | 0 |
| min_co=10, s=50 | 0.0240 | 0.0134 | 0.2240 | 1013.53 | 43,780 | 33,254 | 15.916 | 0 |

**Measured conclusions**

- **Shrinkage does not improve HR@10 or NDCG@10.** Best cell (min_co=5, s=10) reaches HR 0.0292, below the unfiltered baseline 0.0296; all differences (≤ 0.0006 HR) are within sampling noise, and NDCG never exceeds the s=0 value for the same threshold.
- **Shrinkage consistently reduces coverage and increases popularity.** At min_co=3, coverage falls 0.646 → 0.494 and popularity rises 664 → 943 as s goes 0 → 50.
- **Raising min_co hurts quality.** At s=0, HR falls 0.0289 (min_co=3) → 0.0288 (5) → 0.0256 (10); coverage collapses 0.646 → 0.234.
- **No user received fewer than 10 recommendations** in any configuration.

**Decision:** keep `co_shrinkage = 0.0` and `min_co_reviewers = 3` (both defaults). The
shrinkage machinery is implemented, validated and persisted for future experiments, but
there is no evidence to enable it.

**Hypothesis (not measured):** shrinkage may still help *precision on long-tail pairs* or
diversity-sensitive metrics that this HR/NDCG protocol does not capture. That would need a
different evaluation before adoption.

---

## 5. TF-IDF Preprocessing Improvements

### 5.1 Configurable cleaning (`pipeline/features.py`)

| Function | Purpose |
|---|---|
| `strip_html` | removes HTML tags and decodes entities (`&amp;`, `&#39;`) |
| `normalize_whitespace` | collapses whitespace runs, strips edges |
| `remove_measurement_boilerplate` | removes chest/bust/waist/hips/shoulder/sleeve/… key-value pairs with units (`inches`, `cm`, …) |
| `remove_marketing_fluff` | removes generic phrases ("free shipping", "best seller", …) |
| `clean_text` | configurable composition of the above |

Meaningful attributes (denim, leather, cotton, wool, slim fit, oversized, vintage,
casual, formal, waterproof, colour, product type) are **not** removed. Measurements are
only removed when they appear as key/value boilerplate; the removal is switchable.

### 5.2 Feature configurations

`content_fields` selects the fields and `content_field_weights` their influence
(field text is repeated by weight before TF-IDF; descriptions are truncated by
`content_max_description_tokens` so they cannot overwhelm titles):

1. Title-only: `content_fields = ["title"]`
2. Title + description
3. Title + category
4. Title + description + category
5. Weighted title/description/category/brand (default: title 3, category 2, description 1, brand 1)

Other settings: `content_ngram_max`, `content_min_df`, `content_max_features`,
`content_remove_measurements`, `content_remove_marketing`. All are reproducible from
`pipeline/config.py`.

### 5.3 Vocabulary comparison (`data/experiments_tfidf_vocab.py`)

| Metric | Before | After |
|---|---:|---:|
| Vocabulary size | 101,961 | 73,800 |
| Measurement-like terms | 3,985 | 2,214 |
| Measurement term mass share | 3.83 % | 3.47 % |

The top terms by mass are still product-type words (women, men, sleeve, casual, long,
shirts, dress, neck, tops). Measurement terms were never the single largest mass, but
they are now 44 % fewer terms and hold a smaller share.

---

## 6. Content-Only and Blend Evaluation (measured)

**Methodology** (`data/experiments_content_only_eval.py`, `data/experiments_blend_eval.py`):
same temporal LOO split, 10,000 users (seed 42), top-10 ranking. Co-purchase and price
signals are held fixed; only the content matrix changes. The "before" row reproduces every
historical number exactly (content-only 0.0145/0.0072/0.731/266.7, blend 1/8/1
0.0212/0.0113/0.761/347.3, etc.).

| Weighting (tags/co/price) | HR@10 before → after | NDCG@10 before → after | Coverage before → after | Avg. pop. before → after |
|---|---|---|---:|---:|
| content-only (1/0/0) | 0.0145 → **0.0164** | 0.00720 → **0.00807** | 0.7311 → 0.7494 | 266.67 → 280.39 |
| blend 1/8/1 (served default) | 0.0212 → **0.0216** | 0.01132 → **0.01191** | 0.7610 → 0.7676 | 347.34 → 357.36 |
| blend 1/6/1 | 0.0183 → **0.0201** | 0.00989 → **0.01081** | 0.7618 → 0.7714 | 328.32 → 337.40 |
| blend 1/4/1 | 0.0168 → **0.0184** | 0.00883 → **0.00957** | 0.7643 → 0.7740 | 306.86 → 316.08 |
| blend 1/1/1 | 0.0136 → **0.0152** | 0.00722 → **0.00782** | 0.7663 → 0.7776 | 269.52 → 279.56 |

**Measured conclusion:** the improved TF-IDF raises HR@10 and NDCG@10 for content-only
and for every tested blend, and also increases catalog coverage. The gain is largest where
content has more weight. Popularity rises slightly (recommendations are marginally more
mainstream) but stays far below co-only (574.9).

---

## 7. Regression Cases (measured)

**Methodology** (`data/experiments_tfidf_regression.py`): content-only cosine top-10 for
each source product, before vs after. Metrics: category compatibility, type relevance
(title contains the source product-type noun), same-brand share, distinct categories and
score distribution.

| Case | Category compat. | Type relevance | Same-brand | Distinct cats | Mean score |
|---|---:|---:|---:|---:|---:|
| work dress | 0.40 → 0.50 | 0.90 → 0.80 | 0.50 → 0.30 | 5 → 5 | 0.249 → 0.237 |
| hoodie | 0.40 → 0.30 | 0.80 → 0.80 | 0.40 → 0.60 | 5 → 5 | 0.259 → 0.289 |
| shoe stretcher | 1.00 → 1.00 | 1.00 → 1.00 | 0.00 → 0.00 | 1 → 1 | 0.236 → 0.368 |
| jewelry armoire | 0.70 → 0.70 | 1.00 → 1.00 | 0.50 → 0.40 | 3 → 3 | 0.420 → 0.386 |
| gym drawstring bag | 0.70 → 0.90 | 0.70 → 0.70 | 0.10 → 0.10 | 3 → 2 | 0.130 → 0.200 |

**Honest reading:** the per-case outcome is mixed. Work dress and gym bag improve
category alignment; shoe stretcher and jewelry armoire are unchanged on category/type but
produce sharper score separation; hoodie loses some category share while concentrating
more on one brand. The aggregate metric improved, but no single case proves it, and the
named mismatches (cardigan, blazer, men's dress shirt) did not all reproduce in the
content-only top-10, so they cannot be claimed fixed or worsened case-by-case.

**Co-purchase evidence for the same sources** (`data/inspect_regression_neighbors.py`,
historical graph): jewelry armoire and gym drawstring bag have almost no meaningful
co-review support (top co neighbours: 3–4 reviewers, largely unrelated categories), and
shoe stretcher is similar after its first neighbour. This confirms that their bad
neighbours come from weak co-review evidence, not from TF-IDF.

---

## 8. Test Results

`pytest` in `selvedge/api` (test database on port 55433):

```
50 passed, 1 warning in 10.54s
```

- 15 pre-existing tests (unchanged, still passing)
- 17 shrinkage tests (`tests/test_shrinkage.py`): the six-row specification table, zero support, zero strength, negative support/strength, no division by zero, float output, no double application
- 18 TF-IDF tests (`tests/test_features.py`): HTML removal/entity decoding, whitespace, measurement cleanup, fashion-term preservation, marketing removal, missing/empty text, configurable cleaning, field weighting, description truncation, deterministic vocabulary, title-only vocabulary isolation, measurement-free vocabulary, weighted title dominance, empty dataframe

No existing test was weakened or removed.

---

## 9. Known Limitations

- The shrinkage grid evaluates the full cosine matrix; the served pipeline stores only the
  top-50 neighbours per item, so the served graph is a subset of what was scored.
- The min_co=3 filtered evaluation (HR 0.0289) differs from the historical unfiltered
  co-only baseline (0.0296) because the historical harness did not apply `min_co_reviewers`.
- Shrinkage is applied to neighbours selected by the *unshrunk* score, not re-ranked afterwards.
- Content evaluation is single-seed (42); the HR differences of ~0.002 are small relative
  to sampling noise and were not significance-tested.
- Regression cases are content-only; co-driven failures were inspected qualitatively, not re-scored per case.
- No frontend contract changed, so frontend tests were not required.
- README accuracy claims are intentionally unchanged; the measured results above are the
  first evidence that would justify updating them, but that is a separate decision.

---

## 10. References

- Original evaluation: `docs/evaluation.md`
- Architecture: `docs/architecture.md`
- Prior experiment log: `docs/RECOMMENDATION_EXPERIMENTS.md`
- Shrinkage grid results: `data/processed/shrinkage_grid_results.json`
- Content-only results: `data/processed/content_only_eval.json`
- Blend results: `data/processed/blend_eval.json`
- Vocabulary comparison: `data/processed/tfidf_vocabulary_comparison.json`
- Regression cases: `data/processed/tfidf_regression_results.json`
- Experiment scripts: `data/experiments_shrinkage_grid.py`, `data/experiments_content_only_eval.py`,
  `data/experiments_blend_eval.py`, `data/experiments_tfidf_vocab.py`,
  `data/experiments_tfidf_regression.py`, `data/inspect_regression_neighbors.py`

---

*Analysis extended with measured shrinkage and TF-IDF experiments for the Selvedge recommendation accuracy project.*
