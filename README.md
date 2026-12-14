# Routine Tracker Backend

FastAPI + PostgreSQL backend. See `docs/superpowers/specs/` for the design.

## Setup

```bash
uv sync
cp .env.example .env
```

## Dev database

```bash
bash scripts/dev_db.sh        # starts the local Postgres 16 cluster, creates role + dbs
# fallback without a local cluster:
docker compose up -d db
```

## Tests and lint

```bash
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

Tests use `TEST_DATABASE_URL` (default
`postgresql+psycopg://routine:routine@localhost:5432/routine_test`).

## Run the server

```bash
uv run uvicorn app.main:app --reload
```
