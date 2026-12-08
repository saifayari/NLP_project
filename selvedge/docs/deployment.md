# Deployment

Tested locally through a production-style `docker compose build`. A live VPS
was not available in this environment, so the DNS/HTTPS steps below are
instructions rather than an executed deployment.

## 1. Server and DNS

On an Ubuntu 24.04 VPS install Docker Engine and the Compose plugin. Open only
SSH, HTTP and HTTPS in the firewall.

Create a DNS **A** record (and **AAAA** if the server has IPv6):

```
shop.example.com  ->  203.0.113.10
```

Wait for DNS to resolve before starting Caddy, otherwise certificate issuance
will fail. Ports 80 and 443 must be reachable from the internet.

## 2. Production environment

Copy the project to the server and create `.env` from `.env.example`:

```dotenv
POSTGRES_USER=selvedge
POSTGRES_PASSWORD=<a long random password>
POSTGRES_DB=selvedge
POSTGRES_PORT=55433

SITE_ADDRESS=shop.example.com
NEXT_PUBLIC_API_URL=https://shop.example.com
CORS_ORIGINS=https://shop.example.com
API_PORT=8000
WEB_PORT=3000
RATE_LIMIT_PER_MINUTE=300
```

`NEXT_PUBLIC_API_URL` is compiled into the browser bundle, so rebuild the web
image whenever it changes. `SITE_ADDRESS` is a hostname, so Caddy requests and
renews HTTPS certificates automatically. Locally the same file uses `:80`.

## 3. Database and data

```bash
docker compose up -d db
docker compose run --rm api alembic upgrade head
```

Load the precomputed artifacts (the API container can also run this if the
pipeline dependencies are available on the host or in a pipeline image):

```bash
python3.11 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
python -m pipeline.load_db
```

The artifacts are not committed. Copy `data/processed/` from the machine that
ran the pipeline, or run the pipeline on the server.

## 4. Build and start

```bash
docker compose build --pull
docker compose up -d
docker compose ps
curl http://localhost/health
```

Caddy serves the Next.js app at `/` and proxies `/api/*`, `/docs`, `/openapi.json`
and `/health` to FastAPI. Once DNS propagates, `https://shop.example.com`
should redirect from HTTP and present a valid certificate.

## 5. Backups

`pg_dump` is the supported backup (do not copy a live PostgreSQL data
directory):

```bash
mkdir -p backups
docker compose exec -T db pg_dump -U selvedge -d selvedge -Fc \
  > "backups/selvedge-$(date +%Y%m%d-%H%M).dump"
```

Example daily cron entry:

```cron
15 3 * * * cd /opt/selvedge && docker compose exec -T db pg_dump -U selvedge -d selvedge -Fc > backups/selvedge-$(date +\%Y\%m\%d).dump
```

Restore:

```bash
cat backups/selvedge-20261208-0315.dump | \
  docker compose exec -T db pg_restore -U selvedge -d selvedge --clean --if-exists
```

## 6. Updates

```bash
git pull
docker compose build
docker compose up -d
```

The API container runs `alembic upgrade head` before Uvicorn starts.

## Notes

- PostgreSQL, the API and the web port are bound to `127.0.0.1` on the host;
  only Caddy is public.
- Product images are hotlinked from Amazon's image CDN. Cache them in owned
  storage before a public launch if that is required.
- The in-memory rate limiter is per API process. Move it to the edge or Redis
  when running multiple API replicas.
