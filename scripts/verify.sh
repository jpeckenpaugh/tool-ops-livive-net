#!/usr/bin/env bash
# Stage 08 verification harness.
#
# Starts its own gateway on non-default ports with throwaway databases, runs the
# acceptance suite, stops only the processes it started, and exits nonzero if
# any check fails. Evidence lands under var/verify08/ (gitignored).
set -uo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"

SNAPSHOT_OVERRIDE="${TOOLOPS_VERIFY_SNAPSHOT:-}"
while [ $# -gt 0 ]; do
  case "$1" in
    --snapshot)
      if [ $# -lt 2 ]; then
        echo "ERROR: --snapshot requires a ref" >&2
        exit 2
      fi
      SNAPSHOT_OVERRIDE="$2"
      shift 2
      ;;
    *)
      echo "ERROR: unknown argument: $1" >&2
      exit 2
      ;;
  esac
done
SNAPSHOT="$(git rev-parse --verify "${SNAPSHOT_OVERRIDE:-HEAD}^{commit}" 2>/dev/null)" || {
  echo "ERROR: cannot resolve snapshot ref '${SNAPSHOT_OVERRIDE:-HEAD}'" >&2
  exit 2
}

PORT="${TOOLOPS_VERIFY_PORT:-8095}"
SAMPLER_PORT="${TOOLOPS_VERIFY_SAMPLER_PORT:-8096}"
CLONE_PORT="${TOOLOPS_VERIFY_CLONE_PORT:-8097}"
EVIDENCE="$ROOT/var/verify08"
TOKENS="$ROOT/var/tokens-verify.json"
ENDPOINTS="$EVIDENCE/endpoints.json"

CURRENT_PID=""
CURRENT_PORT=""
FAIL=0
declare -a PHASES=()

cleanup() {
  if [ -n "$CURRENT_PID" ]; then
    stop_gateway "$CURRENT_PID" "$CURRENT_PORT" || true
    CURRENT_PID=""
  fi
  rm -f "$TOKENS"
}
trap cleanup EXIT INT TERM

stop_gateway() {
  local pid="$1" port="$2"
  if kill -0 "$pid" 2>/dev/null; then kill "$pid" 2>/dev/null || true; fi
  for _ in $(seq 1 40); do
    kill -0 "$pid" 2>/dev/null || break
    sleep 0.25
  done
  if kill -0 "$pid" 2>/dev/null; then kill -9 "$pid" 2>/dev/null || true; fi
  wait "$pid" 2>/dev/null || true
  local listeners
  listeners="$(lsof -ti "tcp:$port" 2>/dev/null || true)"
  if [ -n "$listeners" ]; then
    # The port was free before we started; any listener now is ours.
    kill $listeners 2>/dev/null || true
    sleep 1
  fi
  if lsof -ti "tcp:$port" >/dev/null 2>&1; then
    echo "ERROR: port $port is still listening after shutdown" >&2
    return 1
  fi
  return 0
}

port_is_free() {
  [ -z "$(lsof -ti "tcp:$1" 2>/dev/null || true)" ]
}

start_gateway() {
  local port="$1" db="$2" interval="$3" log="$4"
  TOOLOPS_DB="$db" \
  TOOLOPS_TOKENS="$TOKENS" \
  TOOLOPS_ENDPOINTS="$ENDPOINTS" \
  TOOLOPS_PORT="$port" \
  TOOLOPS_PROBE_INTERVAL="$interval" \
  TOOLOPS_HOST=127.0.0.1 \
  TOOLOPS_AUDIT_KEY="$ROOT/var/audit.key" \
    ./scripts/run.sh >"$log" 2>&1 &
  CURRENT_PID=$!
  CURRENT_PORT="$port"
  for _ in $(seq 1 60); do
    if curl -fsS -m 2 "http://127.0.0.1:$port/healthz" >/dev/null 2>&1; then
      return 0
    fi
    if ! kill -0 "$CURRENT_PID" 2>/dev/null; then
      echo "ERROR: gateway on $port exited during startup" >&2
      sed -n '1,60p' "$log" >&2
      return 1
    fi
    sleep 0.5
  done
  echo "ERROR: gateway on $port did not become ready" >&2
  return 1
}

run_phase() {
  local name="$1"
  shift
  echo "== $name"
  if "$@"; then
    PHASES+=("$name:PASS")
    echo "   PASS"
  else
    PHASES+=("$name:FAIL")
    echo "   FAIL"
    FAIL=1
  fi
}

rm -rf "$EVIDENCE"
mkdir -p "$EVIDENCE"/s01-compose

for required in var/audit.key configs/tokens.json configs/profiles/verdict.json configs/manifests/verdict-cli.yaml; do
  if [ ! -f "$required" ]; then
    echo "runtime state missing; running scripts/install.sh once"
    ./scripts/install.sh
    break
  fi
done

for port in "$PORT" "$SAMPLER_PORT" "$CLONE_PORT"; do
  if ! port_is_free "$port"; then
    echo "ERROR: port $port is already in use; choose another via TOOLOPS_VERIFY_*_PORT" >&2
    exit 1
  fi
done

# Scenario 1: Compose is recorded as not exercised (R-08.1).
{
  echo "Scenario 1 is not exercised on this host."
  echo "Blocker: Docker daemon unavailable (D-PM-04)."
  echo "Supporting evidence for a local uv start: s11-clean-clone/clone-demo."
  echo "--- docker info ---"
  docker info 2>&1 || true
} > "$EVIDENCE/s01-compose/blocker.txt"
printf 'NOT EXERCISED\n' > "$EVIDENCE/s01-compose/result.txt"
printf 'Docker daemon unavailable (D-PM-04); local uv start is scenario 11 evidence.\n' \
  > "$EVIDENCE/s01-compose/notes.txt"

python3 - "$TOKENS" <<'PY'
import json
import sys

tokens = {
    "tok_verify_owner": {
        "principal": "alice",
        "roles": ["owner", "consumer"],
        "scopes": ["fixture.echo", "time.read", "verdict.value"],
    },
    "tok_verify_approver": {
        "principal": "bob",
        "roles": ["approver", "consumer"],
        "scopes": ["fixture.echo", "time.read", "verdict.value"],
    },
    "tok_verify_consumer": {
        "principal": "carol",
        "roles": ["consumer"],
        "scopes": ["fixture.echo", "time.read", "verdict.value"],
    },
    "tok_verify_dual": {
        "principal": "erin",
        "roles": ["owner", "approver", "consumer"],
        "scopes": ["fixture.echo", "time.read", "verdict.value"],
    },
    "tok_verify_other_approver": {
        "principal": "dave",
        "roles": ["approver"],
        "scopes": ["fixture.echo", "time.read", "verdict.value"],
    },
}
with open(sys.argv[1], "w", encoding="utf-8") as handle:
    json.dump(tokens, handle, indent=2, sort_keys=True)
    handle.write("\n")
PY
chmod 600 "$TOKENS"
cp configs/endpoints.json "$ENDPOINTS"

export TOOLOPS_REPO_ROOT="$ROOT"
export TOOLOPS_VERIFY_EVIDENCE="$EVIDENCE"
export TOOLOPS_VERIFY_ENDPOINTS="$ENDPOINTS"
export TOOLOPS_VERIFY_OWNER_TOKEN="tok_verify_owner"
export TOOLOPS_VERIFY_APPROVER_TOKEN="tok_verify_approver"
export TOOLOPS_VERIFY_CONSUMER_TOKEN="tok_verify_consumer"
export TOOLOPS_VERIFY_DUAL_TOKEN="tok_verify_dual"
export TOOLOPS_VERIFY_OTHER_APPROVER_TOKEN="tok_verify_other_approver"
export TOOLOPS_VERIFY_SNAPSHOT="$SNAPSHOT"
export TOOLOPS_VERIFY_CLONE_PORT="$CLONE_PORT"

run_phase "unit tests (zero-spawn counter)" \
  uv run pytest tests/unit -q --junitxml="$EVIDENCE/junit-unit.xml"

MAIN_DB="$EVIDENCE/main.db"
export TOOLOPS_DB="$MAIN_DB"
export TOOLOPS_VERIFY_URL="http://127.0.0.1:$PORT"
if start_gateway "$PORT" "$MAIN_DB" 0 "$EVIDENCE/gateway-main.log"; then
  run_phase "scenarios 2-8 and 10" \
    uv run pytest tests/acceptance/test_scenarios.py -q \
      --junitxml="$EVIDENCE/junit-scenarios.xml"
  if ! stop_gateway "$CURRENT_PID" "$PORT"; then FAIL=1; fi
  CURRENT_PID=""
else
  PHASES+=("scenarios 2-8 and 10:FAIL")
  FAIL=1
fi

SAMPLER_DB="$EVIDENCE/sampler.db"
export TOOLOPS_DB="$SAMPLER_DB"
export TOOLOPS_VERIFY_URL="http://127.0.0.1:$SAMPLER_PORT"
if start_gateway "$SAMPLER_PORT" "$SAMPLER_DB" 2 "$EVIDENCE/gateway-sampler.log"; then
  run_phase "scenario 9 periodic sampler" \
    uv run pytest tests/acceptance/test_periodic_sampler.py -q \
      --junitxml="$EVIDENCE/junit-sampler.xml"
  if ! stop_gateway "$CURRENT_PID" "$SAMPLER_PORT"; then FAIL=1; fi
  CURRENT_PID=""
else
  PHASES+=("scenario 9 periodic sampler:FAIL")
  FAIL=1
fi

unset TOOLOPS_DB
export TOOLOPS_VERIFY_URL="http://127.0.0.1:$CLONE_PORT"
run_phase "scenario 11 clean clone" \
  uv run pytest tests/acceptance/test_scenario_11.py -q \
    --junitxml="$EVIDENCE/junit-clone.xml"

python3 - "$EVIDENCE" "$SNAPSHOT" "${PHASES[@]}" <<'PY'
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

evidence = Path(sys.argv[1])
snapshot = sys.argv[2]
phases = []
for item in sys.argv[3:]:
    name, _, status = item.rpartition(":")
    phases.append({"phase": name, "status": status})
counts = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
for junit in sorted(evidence.glob("junit-*.xml")):
    root = ET.parse(junit).getroot()
    suites = [root] if root.tag == "testsuite" else root.findall("testsuite")
    for suite in suites:
        for key in counts:
            counts[key] += int(suite.attrib.get(key, 0))
summary = {"snapshot": snapshot, "phases": phases, "junit": counts}
(evidence / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", "utf-8")
print(json.dumps(summary, indent=2))
PY

echo
echo "Snapshot: $SNAPSHOT"
echo "Evidence: $EVIDENCE"
if [ "$FAIL" -ne 0 ]; then
  echo "VERIFICATION FAILED"
  exit 1
fi
echo "VERIFICATION PASSED (scenario 1 is covered separately by scripts/compose-verify.sh)"
exit 0
