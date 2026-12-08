# Decisions

- **pandas instead of Polars.** The brief originally specified Polars, but the
  project owner explicitly asked to use pandas. The pipeline therefore uses
  pandas DataFrames; all other stack choices are unchanged.
- **Python 3.11 for the project venv.** Python 3.14 is installed on the
  development machine, but 3.11 is the oldest supported version in the target
  range and has the broadest wheel compatibility for the scientific stack.
- **PostgreSQL host port 55433.** Port 5432 is already occupied by unrelated
  local containers. Inside Docker Compose the database still listens on 5432;
  only the host mapping changes. Override it with `POSTGRES_PORT`.
- **Local secrets live in `.env`.** Only `.env.example` is committed.
- **Project location.** Selvedge lives in `selvedge/` inside the existing
  workspace repository; unrelated projects are left untouched.
- **Owner-provided raw data.** The 2023 Clothing metadata and reviews were
  already downloaded as gzipped JSONL under
  `nlp_project/selvedge/data/raw`. They are hard-linked into the ignored
  `selvedge/data/raw` for local processing rather than downloaded twice.
- **Working-set selection.** After iterative 5-core filtering over the 80,000
  most-reviewed valid products, the 20,000 items with the most remaining
  interactions are kept, then 5-core is re-applied. The result is 611,455
  users and 4,551,540 interactions (sparsity 0.999628).
- **ASIN fallback.** `B00RLSCLJM` is absent from the 2023 metadata and from
  the 2018 Clothing metadata. The documented demo replacement is
  `B08JJJV897`, a popular Riders by Lee Indigo women's denim jacket.
- **Product category.** The schema's single `category` field uses the most
  specific category in the Amazon category path (the leaf).
- **Remote product images.** Image URLs are Amazon-hosted. Ten sampled URLs
  returned HTTP 200. The app currently hotlinks them and labels the catalog as
  dataset-backed; caching images locally or in object storage is the
  production follow-up.
- **Evaluation sample.** Offline metrics use 10,000 randomly sampled users
  (seed 42) after a time-based leave-one-out split, rather than all 611,455, to
  keep the notebook fast. All 20,000 items remain candidates.
- **Default weights 1 / 8 / 1.** Co-purchase-only had the best raw HR@10 and
  NDCG@10. Among tested blends that keep all three signals active, 1/8/1 was
  the best, so it is the product default while the sliders still expose all
  three components.
- **Docker ports bind to localhost.** Only Caddy is reachable externally;
  Postgres, FastAPI and Next.js are published on `127.0.0.1` for local tools.
