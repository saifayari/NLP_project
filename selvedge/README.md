# Selvedge

A small fashion store whose recommendations are explainable by construction.
Each match percentage is the weighted sum of three precomputed signals, and the
evidence shown under each bar is the evidence stored with that signal.

> The requested ASIN `B00RLSCLJM` is absent from both the 2023 and 2018
> Clothing metadata. The documented demo replacement is **`B08JJJV897`**
> (Riders by Lee Indigo Women's Denim Jacket).

## Stack

Python 3.11 · pandas · NumPy · SciPy · scikit-learn · PostgreSQL 16 · FastAPI ·
SQLAlchemy 2 · Pydantic v2 · Alembic · Next.js App Router · TypeScript ·
Tailwind CSS · Docker Compose · Caddy · pytest · Playwright · GitHub Actions

## Architecture

```mermaid
flowchart LR
  A[Amazon Reviews 2023<br/>Clothing JSONL.gz] --> B[Offline pipeline]
  B --> C[(PostgreSQL 16<br/>products + item_neighbors)]
  C --> D[FastAPI]
  D --> E[Next.js App Router]
  E --> F[Caddy / HTTPS]
```

The offline pipeline cleans the data, builds a bounded working set, computes
TF-IDF, co-purchase and price neighbours, and loads them into Postgres. A
request only merges neighbour rows, applies the user's weights, sorts and
returns evidence. See [`docs/architecture.md`](docs/architecture.md).

Current working set: **20,000 items, 611,455 users, 4,551,540 interactions**
(sparsity 0.999628). The stored graph has 2,346,495 neighbour rows.

## Quick start

### Prerequisites

- Docker Desktop
- Python 3.11+
- Node.js 22+
- The Amazon Reviews 2023 Clothing metadata and reviews as gzipped JSONL in
  `data/raw/` (not committed):
  - `meta_Clothing_Shoes_and_Jewelry.jsonl.gz`
  - `Clothing_Shoes_and_Jewelry.jsonl.gz`

The raw files are large. `pipeline/download.py` will fetch them from Hugging
Face if they are missing and network access is available.

### Local services

```bash
cp .env.example .env          # set a local Postgres password
docker compose up -d db
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements-dev.txt
```

PostgreSQL is exposed on `localhost:55433` because `5432` is often already in
use; see [`docs/decisions.md`](docs/decisions.md).

### Build the data

```bash
python -m pipeline.download      # verifies the ASIN and locates/downloads files
python -m pipeline.clean         # clean, 5-core filter, select the subset
python -m pipeline.features      # TF-IDF + user-item matrices
python -m pipeline.similarities  # tags / co / price neighbours
```

### Migrate and load

```bash
cd api
../.venv/bin/python -m alembic upgrade head   # Windows: ..\.venv\Scripts\python
cd ..
python -m pipeline.load_db
```

### Run the app

```bash
# terminal 1
cd api && ../.venv/bin/python -m uvicorn app.main:app --reload --port 8000

# terminal 2
cd web && npm install && npm run dev
```

Open `http://localhost:3000`, the demo product at
`http://localhost:3000/product/B08JJJV897`, and the API docs at
`http://localhost:8000/docs`.

### Everything in Docker

```bash
docker compose build
docker compose up -d
```

Caddy is at `http://localhost` (`SITE_ADDRESS=:80` locally). For a production
subdomain and HTTPS, see [`docs/deployment.md`](docs/deployment.md).

## API

| Method | Path | Notes |
|---|---|---|
| GET | `/api/products?q=&category=&page=` | 24 per page; returns category facets |
| GET | `/api/products/{asin}` | 404 for unknown ASIN |
| GET | `/api/products/{asin}/recommendations?w_tags=1&w_co=8&w_price=1&limit=4` | weights 0–10; 422 if all zero |
| GET | `/health` | health probe |

A recommendation item includes the overall `score`, each component's
`score`, and its evidence (`shared_terms`, `co_reviewers`/`lift`, or
`price_a`/`price_b`). The default weights come from the offline evaluation:
co-purchase alone had the best raw Hit Rate@10, while **1/8/1** was the best
tested blend that keeps all three signals active. See
[`docs/evaluation.md`](docs/evaluation.md).

## Tests

```bash
# backend (the suite creates and seeds selvedge_test)
cd api && ../.venv/bin/python -m pytest

# end-to-end (API + web must be running; Playwright starts the web server)
cd web && npm run test:e2e
```

The backend suite covers the pure scoring function, weighted ranking, missing
components, cold start, validation, 404s and search. Playwright covers the
catalog, the product page, recommendation evidence, and the slider changing the
ranking after the debounce.

## Repository layout

```
selvedge/
├─ pipeline/      download, clean, features, similarities, load_db, config
├─ notebooks/     01_explore.ipynb, 02_evaluate.ipynb
├─ api/           FastAPI app, SQLAlchemy models, Alembic, pytest
├─ web/           Next.js App Router + Tailwind
├─ docs/          architecture, evaluation, deployment, decisions, future work
├─ docker-compose.yml
├─ Caddyfile
├─ .env.example
├─ Makefile
└─ .github/workflows/ci.yml
```

## Data and images

Product images are remote Amazon CDN URLs. Ten sampled URLs returned HTTP 200.
The app currently hotlinks them; caching them in owned storage is listed in
[`docs/future-work.md`](docs/future-work.md). No secrets or raw data are
committed.
