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

port_in_use() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }
for port in 8000 4173; do
  if port_in_use "$port"; then
    echo "port $port is already in use; stop that server first (e2e needs 8000 and 4173 free)" >&2
    exit 1
  fi
done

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
  local url="$1" pid="$2"
  for _ in $(seq 1 60); do
    if ! kill -0 "$pid" 2>/dev/null; then
      echo "server for $url exited before becoming ready" >&2
      return 1
    fi
    curl -fs -o /dev/null "$url" && return 0
    sleep 1
  done
  echo "timed out waiting for $url" >&2
  return 1
}
wait_for http://localhost:8000/api/auth/status "${PIDS[0]}"
wait_for http://localhost:4173/api/auth/status "${PIDS[1]}"
kill -0 "${PIDS[0]}" && kill -0 "${PIDS[1]}"

npx playwright test --trace off
