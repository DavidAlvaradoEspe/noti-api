#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Docker Compose validates `${VAR:?}` across all services in compose.yaml even when
# only the `test` profile is selected. Provide dummy interpolation values so
# `./up_test.sh` works on a fresh clone with no `.env` file (the `test` service
# itself only receives `TEST_DATABASE_URL`).
export POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-compose-test-placeholder}"
export SECRET_KEY="${SECRET_KEY:-compose-test-placeholder}"
export SES_FROM_EMAIL="${SES_FROM_EMAIL:-noreply@example.com}"

cleanup() {
  docker compose --profile test rm -fsv db-test >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "==> Building test environment and running full test suite (unit + integration) in Docker..."
docker compose --profile test run --build --rm test pytest -q "$@"
