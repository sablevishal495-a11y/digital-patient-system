#!/usr/bin/env bash
# Creates .env with random secrets. Never overwrites an existing .env.
set -euo pipefail
cd "$(dirname "$0")/../.."
if [ -f .env ]; then echo ".env already exists. Nothing changed."; exit 0; fi
random_hex() { od -An -N32 -tx1 /dev/urandom | tr -d ' \n'; }
umask 077
while IFS= read -r line || [ -n "$line" ]; do
  case "$line" in
    POSTGRES_PASSWORD=|DB_OWNER_PASSWORD=|DB_APP_PASSWORD=|REDIS_PASSWORD=|SECRET_KEY=|FIELD_ENCRYPTION_KEY=)
      printf '%s%s\n' "$line" "$(random_hex)" ;;
    *) printf '%s\n' "$line" ;;
  esac
done < .env.example > .env
echo "Created .env with random secrets. Next: docker compose up --build -d --wait"
