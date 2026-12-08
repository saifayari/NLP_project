# Architecture

Selvedge is split into an offline Python pipeline and an online FastAPI +
Next.js application. The heavy work (text vectors, co-occurrence, price
comparisons) happens before a request. A request only merges precomputed rows,
applies weights, sorts, and formats evidence.

```mermaid
flowchart LR
  A[Amazon Reviews 2023<br/>Clothing JSONL.gz] --> B[download.py]
  B --> C[clean.py]
  C --> D[products.parquet<br/>interactions.parquet]
  D --> E[features.py]
  E --> F[similarities.py]
  F --> G[item_neighbors.parquet]
  C --> H[(PostgreSQL 16)]
  G --> H
  H --> I[FastAPI]
  I --> J[Next.js App Router]
  J --> K[Caddy / HTTPS]
```

## Data and working set

- Source: Amazon Reviews 2023, category Clothing, Shoes & Jewelry, metadata and
  reviews in gzipped JSONL. The raw files total about 11.2 GB compressed and
  are not committed.
- ASIN check: `B00RLSCLJM` is absent from the 2023 metadata and from the 2018
  Clothing metadata checked as the required fallback. The documented demo
  replacement is `B08JJJV897` (Riders by Lee Indigo women's denim jacket).
- Metadata is filtered to items with a title, image URL and positive price. The
  pipeline keeps the most-reviewed valid products as a candidate pool.
- Reviews for candidates are streamed and filtered, then users and items are
  repeatedly filtered to at least 5 reviews each until stable.
- Final working set: **20,000 items, 611,455 users, 4,551,540 interactions**,
  sparsity **0.999628**, 579 leaf categories.
- The default demo product is in the set because the replacement is one of the
  most-reviewed denim items.

The full source data is far larger than the subset; the subset size is
`SUBSET_SIZE` in `.env` and `pipeline/config.py`.

## Offline pipeline

| Step | File | Output |
|---|---|---|
| Acquire / locate data | `pipeline/download.py` | raw JSONL under `data/raw` |
| Clean and select | `pipeline/clean.py` | `products.parquet`, `interactions.parquet`, summaries |
| Vectorise | `pipeline/features.py` | TF-IDF matrix, user-item matrix |
| Neighbours | `pipeline/similarities.py` | `item_neighbors.parquet` |
| Load | `pipeline/load_db.py` | rows in PostgreSQL |

### Similarity components

1. **Similar traits (`tags`)**
   - Text: title + brand + category + description.
   - `TfidfVectorizer(ngram_range=(1, 2), stop_words="english", min_df=2,
     max_features=200_000, sublinear_tf=True)`.
   - Cosine similarity, computed in item chunks over the sparse matrix.
   - Top 50 neighbours per item.
   - Evidence: top shared terms from the elementwise product of the two
     TF-IDF vectors.
2. **Bought together (`co`)**
   - Binary user-by-item matrix `R` from the selected interactions.
   - `C = Rᵀ R`; score `C_ij / sqrt(n_i n_j)`.
   - Pairs with fewer than 3 co-reviewers are dropped; top 50 kept.
   - Evidence: `co_reviewers` and `lift = co_reviewers * users / (n_i n_j)`.
3. **Price closeness (`price`)**
   - Only within the same leaf category:
     `1 - |pa - pb| / max(pa, pb)`.
   - Top 50 per item.
   - Evidence: both prices.

Generated graph: **2,346,495 rows** (1,000,000 tags, 491,109 co,
855,386 price). A few items have no co or price neighbour; the API handles that.

## Database

Alembic owns the schema (`api/alembic/versions/0001_initial.py`):

```
products(asin PK, title, brand, category, price NUMERIC, image_url, description)
item_neighbors(
  asin, neighbor_asin, component CHECK IN ('tags','co','price'),
  score REAL, evidence JSONB,
  PRIMARY KEY (asin, neighbor_asin, component))
INDEX (asin, component), INDEX (neighbor_asin)
```

The extra `neighbor_asin` index supports cold-start popularity lookup. All
evidence is stored as JSONB and returned verbatim (merged with scores) by the
API.

## Online system

`GET /api/products` supports `q`, `category` and `page` (24 per page).
`GET /api/products/{asin}` returns one product or 404.
`GET /api/products/{asin}/recommendations` accepts `w_tags`, `w_co`,
`w_price` (0–10, default 1/8/1) and `limit` (1–20, default 4).

For a request:

1. Load every neighbor row for the seed ASIN (one indexed query).
2. Merge by `neighbor_asin`; a missing component has score 0 and empty evidence.
3. Compute
   `(w_tags*tags + w_co*co + w_price*price) / (w_tags + w_co + w_price)`.
4. Sort descending with ASIN as the tie-break; return the requested limit.
5. If the seed has no co-purchase neighbours, leave that weight out and fill
   remaining slots from the most-connected products in the same category. Those
   cards carry `source: popular_fallback` and a note.

All weights zero returns 422. Unknown ASINs return 404. CORS origins come from
`CORS_ORIGINS`. A per-process in-memory limiter returns 429 with `Retry-After`
when `RATE_LIMIT_PER_MINUTE` is exceeded. OpenAPI is served at `/docs`.

Measured locally on the 20k subset: recommendation endpoint median **13.6 ms**,
p95 **16.6 ms** over 30 warm requests.

## Frontend

Next.js App Router with TypeScript and Tailwind CSS 4.

- `/` catalog grid, search, category filter, pagination.
- `/product/[asin]` server-rendered product details; client slider panel with
  a 150 ms debounce and abortable fetches.
- `/how-it-works` plain-language explanation of the three signals and the
  formula.

Cards show the overall match percentage, one bar per component, and an
evidence sentence derived from the API evidence. Loading, empty, error and
404 states are handled. Light/dark mode follows the system until toggled.

## Images

Product images are remote `m.media-amazon.com` URLs. Ten sampled URLs returned
HTTP 200. The app currently hotlinks them and labels the catalog as
dataset-backed. For a public deployment the safe follow-up is to cache
thumbnails in owned storage; this is also recorded in
[`future-work.md`](future-work.md).
