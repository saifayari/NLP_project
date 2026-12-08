# Selvedge

A small fashion store with explainable recommendations. Every match percentage
on the site is the weighted result of three precomputed signals: similar traits,
bought together, and price closeness.

## Local development

Prerequisites: Docker Desktop, Python 3.11+, Node.js.

```bash
cp .env.example .env   # then set a local password
docker compose up -d db
py -3.11 -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt
```

The development database listens on `localhost:55433` because `5432` is often
already in use on developer machines. See `docs/decisions.md`.

Full setup, architecture and deployment instructions will be added as the
project phases are completed.
