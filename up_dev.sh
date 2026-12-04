#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

generate_hex() {
  local num_bytes="$1"
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex "$num_bytes"
  elif command -v python3 >/dev/null 2>&1; then
    python3 -c "import secrets; print(secrets.token_hex($num_bytes))"
  elif command -v python >/dev/null 2>&1; then
    python -c "import secrets; print(secrets.token_hex($num_bytes))"
  elif [[ -r /dev/urandom ]]; then
    od -An -tx1 -N "$num_bytes" /dev/urandom | tr -d ' \n'
  else
    echo "ERROR: Could not find openssl, python, or /dev/urandom to generate secrets." >&2
    exit 1
  fi
}

if [[ ! -f .env ]]; then
  if [[ ! -f .env.example ]]; then
    echo "ERROR: .env.example not found in ${SCRIPT_DIR}." >&2
    exit 1
  fi

  echo "==> Generating .env from .env.example with random local secrets..."
  SECRET_KEY="$(generate_hex 32)"
  POSTGRES_PASSWORD="$(generate_hex 16)"

  (
    umask 077
    awk \
      -v secret_key="$SECRET_KEY" \
      -v pg_password="$POSTGRES_PASSWORD" '
      /^SECRET_KEY=$/ { print "SECRET_KEY=" secret_key; next }
      /^POSTGRES_PASSWORD=$/ { print "POSTGRES_PASSWORD=" pg_password; next }
      /^DATABASE_URL=/ { sub(/:change_me@/, ":" pg_password "@"); print; next }
      { print }
    ' .env.example > .env
  )
  chmod 600 .env
  echo "==> Created .env (permissions 600)."
else
  echo "==> Using existing .env file."
fi

echo "==> Starting PostgreSQL, applying Alembic migrations, and launching Noti API..."
exec docker compose up --build "$@"
