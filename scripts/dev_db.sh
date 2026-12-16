#!/usr/bin/env bash
# Idempotently start local Postgres and create the routine role + databases.
set -euo pipefail

if command -v pg_lsclusters >/dev/null 2>&1; then
  if ! pg_lsclusters | awk '$1=="16" && $2=="main" && $4=="online"' | grep -q .; then
    pg_ctlcluster 16 main start
  fi
  for _ in $(seq 1 30); do
    pg_isready -q && break
    sleep 1
  done
else
  echo "run: docker compose up -d db"
  exit 0
fi

as_postgres() {
  if [ "$(id -un)" = "postgres" ]; then "$@"; else runuser -u postgres -- "$@"; fi
}
psql_pg() { as_postgres psql -v ON_ERROR_STOP=1 -tAq "$@"; }

if [ -z "$(psql_pg -c "SELECT 1 FROM pg_roles WHERE rolname='routine'")" ]; then
  psql_pg -c "CREATE ROLE routine LOGIN PASSWORD 'routine' CREATEDB"
fi
for db in routine_dev routine_test; do
  if [ -z "$(psql_pg -c "SELECT 1 FROM pg_database WHERE datname='$db'")" ]; then
    psql_pg -c "CREATE DATABASE $db OWNER routine"
  fi
done
echo "Postgres ready: routine_dev, routine_test"
