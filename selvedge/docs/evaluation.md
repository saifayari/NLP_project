# Offline evaluation

Evaluation code lives in [`notebooks/02_evaluate.ipynb`](../notebooks/02_evaluate.ipynb).
The notebook was executed against the real 20,000-item working set.

## Protocol

- **Split:** time-based leave-one-out. For each of the 611,455 users, the last
  interaction is hidden and the rest is training.
- **Sample:** 10,000 users drawn with `numpy` seed 42. All 20,000 items are
  candidates. Items already seen in training are excluded.
- **Models:** content-only TF-IDF, co-purchase-only (training split only,
  cosine-normalised), and weighted blends of similar traits / bought together /
  price closeness.
- **Metrics:** Hit Rate@10, NDCG@10, catalog coverage, and the average training
  popularity of the ten recommended items.

## Results

| Model | HR@10 | NDCG@10 | Coverage | Avg. popularity |
|---|---:|---:|---:|---:|
| bought-together only | **0.0296** | **0.0159** | 0.761 | 574.9 |
| blend 1 / 8 / 1 | 0.0212 | 0.0113 | 0.761 | 347.3 |
| blend 1 / 6 / 1 | 0.0183 | 0.0099 | 0.762 | 328.3 |
| blend 1 / 4 / 1 | 0.0168 | 0.0088 | 0.764 | 306.9 |
| blend 2 / 4 / 1 | 0.0164 | 0.0082 | 0.751 | 289.5 |
| similar-traits only | 0.0145 | 0.0072 | 0.731 | 266.7 |
| blend 5 / 4 / 2 | 0.0144 | 0.0074 | 0.747 | 273.1 |
| blend 1 / 1 / 1 | 0.0136 | 0.0072 | 0.766 | 269.5 |

Co-purchase is the strongest single signal on this subset. Among blends that
keep all three signals non-zero, **1 / 8 / 1** is the best tested. It is the
default in `pipeline/config.py`, `api/app/config.py` and the product page.
The pure co-purchase setting remains available by moving the other sliders to
zero; it wins on hit rate at the cost of much higher popularity concentration.

## Manual inspection

Thirty products were sampled with seed 7 and their top neighbours per component
were read by hand. Examples of obvious problems:

| Seed | Bad neighbour | Why |
|---|---|---|
| `B0B9WLT6CZ` (work dress) | `B08F42CGRR` (cardigan) | TF-IDF latched onto sizing boilerplate (`length 40`, `chest`, `shoulder 15`) rather than product type. |
| `B0757PBZHJ` (hoodie) | `B0BM5LBT8F` (blazer) | Same problem: shared measurement tokens (`bust`, `sleeve length`). |
| `B09L8BFF45` (shoe stretcher) | `B0BC2SV62T` (men's dress shirt) | Only 3 co-reviewers, lift 41.9; a rare co-occurrence with no semantic fit. |
| `B0C2NVX97D` (jewelry armoire) | `B01H54X6CM` (pencil dress) | Only 3 co-reviewers, lift 12.3. |
| `B08RRR15CT` (gym drawstring bag) | `B0C4TNBGVG` (Hanes hoodie) | Only 3 co-reviewers, lift 6.7. |

Other observations:

- Content neighbours are frequently the same brand and product family
  (`Ekouaer` nightgowns, `Jockey` briefs, `Riders by Lee` jeans). This is
  coherent but not very diverse.
- Price neighbours are generally sensible because they are constrained to the
  same leaf category. Items in a one-item category have no price neighbour at
  all.
- High-lift, three-reviewer co-purchase pairs are the main source of nonsense.
  A shrinkage term or a larger minimum co-reviewer threshold would reduce them,
  but would change the specified formula; it is listed in
  [`future-work.md`](future-work.md).
