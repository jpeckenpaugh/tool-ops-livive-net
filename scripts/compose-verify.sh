#!/usr/bin/env bash
# Stage 10 verification: cold start, live lifecycle, network proof, persistence,
# teardown. Every failure is fatal; evidence lands in var/stage10/.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
PY="${PYTHON:-python3}"
COMPOSE=(docker compose)
EVIDENCE="$ROOT/var/stage10"
mkdir -p "$EVIDENCE"

if [ "${COMPOSE_SKIP_UP:-0}" != "1" ]; then
  scripts/compose-up.sh
fi

echo "== MCP readiness evidence"
for service in everything time gateway; do
  container="$("${COMPOSE[@]}" ps -q "$service")"
  docker inspect --format '{{json .State.Health}}' "$container" \
    > "$EVIDENCE/health-$service.json"
done
"$PY" - "$EVIDENCE" <<'PY'
import json, os, sys
evidence = sys.argv[1]
for service in ("everything", "time", "gateway"):
    with open(os.path.join(evidence, f"health-{service}.json")) as handle:
        health = json.load(handle)
    last = health["Log"][-1]
    print(f"{service}: {health['Status']} (exit {last['ExitCode']}) {last['Output'].strip()}")
    if health["Status"] != "healthy":
        raise SystemExit(f"{service} is not healthy")
PY

echo "== live lifecycle"
"$PY" - <<'PY'
import json, os, sys, urllib.error, urllib.request

root = os.getcwd()
evidence = os.path.join(root, "var/stage10")
base = os.environ.get("TOOLOPS_URL", "http://127.0.0.1:8080").rstrip("/")
tokens = json.loads(open(os.path.join(root, "configs/tokens.json")).read())

def token_for(role):
    return next(k for k, v in tokens.items() if role in v.get("roles", []))

OWNER = token_for("owner")
APPROVER = next(
    k for k, v in tokens.items()
    if "approver" in v.get("roles", []) and k != OWNER
)
CONSUMER = token_for("consumer")

def call(method, path, token, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request(
        base + path,
        data=data,
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + token},
        method=method,
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as exc:
        body = exc.read().decode()
        raise SystemExit(f"{method} {path} -> {exc.code}: {body[:600]}")

def save(name, value):
    with open(os.path.join(evidence, name), "w") as handle:
        json.dump(value, handle, indent=2, sort_keys=True)
        handle.write("\n")

discoveries = {}
for alias in ("everything-http", "time-http"):
    status, body = call("POST", "/discover", OWNER, {"alias": alias})
    discoveries[alias] = body
    save(f"discovery-{alias}.json", body)
    print(f"discover {alias}: {body['protocol']} {body['server'].get('name')}@{body['server'].get('version')}")

cases = [
    {
        "name": "echo-live",
        "suite": "echo-live",
        "manifest": "configs/manifests/echo-live.yaml",
        "input": {"message": "blue"},
        "check": lambda out: out.get("message") == "Echo: blue",
        "label": "message == 'Echo: blue'",
    },
    {
        "name": "convert-time-live",
        "suite": "convert-time-live",
        "manifest": "configs/manifests/convert-time-live.yaml",
        "input": {"time": "09:00", "source_timezone": "UTC", "target_timezone": "Asia/Tokyo"},
        "check": lambda out: "T18:00:00+09:00" in (out.get("time") or "")
        and out.get("target_timezone") == "Asia/Tokyo",
        "label": "target 18:00 Asia/Tokyo",
    },
]

results = {}
for case in cases:
    manifest_text = open(os.path.join(root, case["manifest"])).read()
    status, registered = call(
        "POST", f"/tools/{case['name']}/versions", OWNER, {"manifest": manifest_text}
    )
    assert status == 201, registered
    status, evaluation = call(
        "POST",
        f"/tools/{case['name']}/versions/{registered['version']}/evaluate",
        OWNER,
        {"suite": case["suite"]},
    )
    if evaluation.get("status") != "passed":
        raise SystemExit(f"{case['name']} evaluation {evaluation.get('status')}: {evaluation}")
    status, approval = call(
        "POST",
        f"/tools/{case['name']}/versions/{registered['version']}/approve",
        APPROVER,
        {"reason": "stage 10 live qualification"},
    )
    status, promotion = call(
        "POST",
        f"/tools/{case['name']}/promote",
        APPROVER,
        {"version": registered["version"], "expected_generation": 0},
    )
    status, invocation = call(
        "POST",
        f"/tools/{case['name']}/invoke",
        CONSUMER,
        {"input": case["input"], "version": registered["version"]},
    )
    if not case["check"](invocation.get("output") or {}):
        raise SystemExit(f"{case['name']} output unexpected: {invocation}")
    results[case["name"]] = {
        "registered": registered,
        "evaluation": evaluation,
        "approval": approval,
        "promotion": promotion,
        "invocation": invocation,
    }
    save(f"lifecycle-{case['name']}.json", results[case["name"]])
    print(
        f"{case['name']}: evaluated passed, approved, promoted to generation "
        f"{invocation['generation']}, invoked {invocation['output']} ({case['label']})"
    )

save("lifecycle.json", results)
print("live lifecycle passed for both servers")
PY

echo "== compose-network proof"
{
  "${COMPOSE[@]}" exec -T gateway /app/.venv/bin/python - <<'PY'
import socket
for name, port in (("everything", 3001), ("time", 3002)):
    infos = {info[4][0] for info in socket.getaddrinfo(name, port, proto=socket.IPPROTO_TCP)}
    print(f"{name}:{port} resolves to {sorted(infos)}")
import urllib.request
try:
    urllib.request.urlopen("http://127.0.0.1:3001/mcp", timeout=2)
    print("ERROR: gateway reached a loopback MCP server")
    raise SystemExit(1)
except Exception as exc:
    print(f"127.0.0.1:3001 not reachable from the gateway ({type(exc).__name__})")
PY
} | tee "$EVIDENCE/network.txt"

echo "== persistence across a restart on the same volume"
"${COMPOSE[@]}" down
"${COMPOSE[@]}" up -d --wait --wait-timeout 180
"$PY" - <<'PY'
import json, os, urllib.request
root = os.getcwd()
base = os.environ.get("TOOLOPS_URL", "http://127.0.0.1:8080").rstrip("/")
tokens = json.loads(open(os.path.join(root, "configs/tokens.json")).read())
consumer = next(k for k, v in tokens.items() if "consumer" in v.get("roles", []))
request = urllib.request.Request(
    base + "/tools/echo-live", headers={"Authorization": "Bearer " + consumer}
)
with urllib.request.urlopen(request, timeout=30) as response:
    tool = json.loads(response.read())
if not tool.get("active") or tool["active"].get("version") != "1.0.0":
    raise SystemExit(f"active pointer did not persist: {tool}")
invoke = urllib.request.Request(
    base + "/tools/echo-live/invoke",
    data=json.dumps({"input": {"message": "after-restart"}}).encode(),
    headers={"Content-Type": "application/json", "Authorization": "Bearer " + consumer},
    method="POST",
)
with urllib.request.urlopen(invoke, timeout=30) as response:
    body = json.loads(response.read())
if body["output"]["message"] != "Echo: after-restart":
    raise SystemExit(f"post-restart invocation unexpected: {body}")
with open(os.path.join(root, "var/stage10/persistence.json"), "w") as handle:
    json.dump({"active": tool["active"], "invocation": body}, handle, indent=2, sort_keys=True)
    handle.write("\n")
print(f"active pointer survived: version {tool['active']['version']} generation {tool['active']['generation']}")
print(f"post-restart invocation: {body['output']}")
PY

echo "== teardown"
"${COMPOSE[@]}" down --volumes
if "${COMPOSE[@]}" ps -a --format '{{.Name}}' | grep -q .; then
  echo "containers remain after teardown" >&2
  "${COMPOSE[@]}" ps -a
  exit 1
fi
if docker volume ls --format '{{.Name}}' | grep -q '^toolops-stage10_'; then
  echo "volumes remain after teardown" >&2
  exit 1
fi
echo "no containers, networks or volumes remain; evidence in var/stage10/"
