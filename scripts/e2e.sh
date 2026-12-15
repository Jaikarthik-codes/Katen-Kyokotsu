#!/usr/bin/env bash
# End-to-end smoke test: real backend (fresh routine_e2e DB) + built frontend + Playwright.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export PATH="$HOME/.local/bin:$PATH"

DB_URL="postgresql+psycopg://routine:routine@localhost:5432/routine_e2e"
PIDS=()
cleanup() {
  for pid in "${PIDS[@]:-}"; do
    [ -n "$pid" ] && kill "$pid" 2>/dev/null || true
  done
  for pid in "${PIDS[@]:-}"; do
    [ -n "$pid" ] && wait "$pid" 2>/dev/null || true
  done
}
trap cleanup EXIT INT TERM

bash scripts/dev_db.sh

as_postgres() {
  if [ "$(id -un)" = "postgres" ]; then "$@"; else runuser -u postgres -- "$@"; fi
}
as_postgres psql -v ON_ERROR_STOP=1 -q -c "DROP DATABASE IF EXISTS routine_e2e WITH (FORCE)"
as_postgres psql -v ON_ERROR_STOP=1 -q -c "CREATE DATABASE routine_e2e OWNER routine"

uv sync
export DATABASE_URL="$DB_URL"
uv run alembic upgrade head

ENV=development SETUP_TOKEN=e2e-token .venv/bin/uvicorn app.main:app --port 8000 &
PIDS+=($!)

cd frontend
npm run build
./node_modules/.bin/vite preview --port 4173 --strictPort &
PIDS+=($!)

wait_for() {
  for _ in $(seq 1 60); do
    curl -fs -o /dev/null "$1" && return 0
    sleep 1
  done
  echo "timed out waiting for $1" >&2
  return 1
}
wait_for http://localhost:8000/api/auth/status
wait_for http://localhost:4173/api/auth/status

npx playwright test --trace off
