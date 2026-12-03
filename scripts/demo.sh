#!/usr/bin/env bash
# Exercise the full lifecycle over HTTP.
#
# Self-contained: if no gateway answers /healthz, start scripts/run.sh in the
# background, wait for readiness, run the demo, then stop only that server.
# An already-running gateway is reused and left alone.
#
# Requires a fresh registry (empty var/toolops.db) so generations start at zero.
set -euo pipefail
cd "$(dirname "$0")/.."

URL="${TOOLOPS_URL:-http://127.0.0.1:8080}"
SERVER_PID=""

stop_started_server() {
  if [ -n "$SERVER_PID" ]; then
    kill "$SERVER_PID" 2>/dev/null || true
    wait "$SERVER_PID" 2>/dev/null || true
    SERVER_PID=""
  fi
}
trap 'stop_started_server' EXIT INT TERM

if ! curl -fsS -m 2 "$URL/healthz" >/dev/null 2>&1; then
  echo "no gateway at $URL — starting one for the demo"
  ./scripts/run.sh > var/demo-server.log 2>&1 &
  SERVER_PID=$!

  ready=0
  for _ in $(seq 1 30); do
    if curl -fsS -m 2 "$URL/healthz" >/dev/null 2>&1; then
      ready=1
      break
    fi
    if ! kill -0 "$SERVER_PID" 2>/dev/null; then
      echo "gateway exited during startup; see var/demo-server.log" >&2
      exit 1
    fi
    sleep 1
  done

  if [ "$ready" -ne 1 ]; then
    echo "gateway did not become ready at $URL within 30s" >&2
    exit 1
  fi
fi

set +e
uv run python scripts/demo.py "$@"
status=$?
set -e
exit "$status"
