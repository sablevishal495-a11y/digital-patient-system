#!/usr/bin/env bash
# Runs every automated check. The app must be running: docker compose up --build -d --wait
set -uo pipefail
cd "$(dirname "$0")/../.."
logs="$(mktemp -d)"
docker compose --profile test build -q api-tests web-checks e2e || exit 1

# Login limits would otherwise stop a second run within ten minutes. Sample data only.
docker compose exec -T redis sh -c \
  'export REDISCLI_AUTH="$REDIS_PASSWORD"; redis-cli --scan --pattern "rate:*" | xargs -r redis-cli del' >/dev/null

# The three suites do not depend on each other, so they run at the same time.
for suite in api-tests web-checks e2e; do
  (docker compose --profile test run --rm --no-deps -T "$suite" >"$logs/$suite" 2>&1; echo $? >"$logs/$suite.exit") &
done
wait
failed=0
for suite in api-tests web-checks e2e; do
  code="$(cat "$logs/$suite.exit")"
  echo "===== $suite: $([ "$code" = 0 ] && echo PASSED || echo FAILED) ====="
  if [ "$code" = 0 ]; then tail -n 6 "$logs/$suite"; else cat "$logs/$suite"; failed=1; fi
done
rm -rf "$logs"
exit $failed
