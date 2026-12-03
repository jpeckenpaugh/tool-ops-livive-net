#!/usr/bin/env bash
# Bring the stage 10 stack up cold and prove MCP readiness, not just TCP.
# Readiness = Compose healthchecks (JSON-RPC initialize) + Tool Ops discovery.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
PY="${PYTHON:-python3}"
COMPOSE=(docker compose)

export TOOLOPS_URL="${TOOLOPS_URL:-http://127.0.0.1:8080}"

# Runtime secrets are never committed or baked into an image (R-10.7, R-10.11).
# Always ensure the four demo credentials, not only when the files are absent.
if [ ! -s var/audit.key ] || [ ! -f configs/tokens.json ]; then
  echo "== generating runtime secrets via scripts/install.sh"
  scripts/install.sh
else
  scripts/install.sh --tokens-only
fi
chmod 600 var/audit.key configs/tokens.json 2>/dev/null || true

if [ "${COMPOSE_SKIP_BUILD:-0}" != "1" ]; then
  echo "== building images"
  "${COMPOSE[@]}" build
fi

echo "== starting stack"
"${COMPOSE[@]}" up -d --wait --wait-timeout 240

echo "== host health probe"
"$PY" - <<'PY'
import json, os, sys, time, urllib.request
url = os.environ["TOOLOPS_URL"].rstrip("/") + "/healthz"
deadline = time.time() + 30
last = None
while time.time() < deadline:
    try:
        with urllib.request.urlopen(url, timeout=3) as response:
            body = json.loads(response.read())
        if body.get("status") == "ok":
            print(f"healthz: {body}")
            sys.exit(0)
        last = body
    except Exception as exc:  # noqa: BLE001
        last = exc
    time.sleep(1)
print(f"healthz did not pass: {last}", file=sys.stderr)
sys.exit(1)
PY

echo "== discovery probes"
"$PY" - <<'PY'
import json, os, sys, urllib.request
root = os.getcwd()
base = os.environ["TOOLOPS_URL"].rstrip("/")
tokens = json.loads(open(os.path.join(root, "configs/tokens.json")).read())
owner = next(k for k, v in tokens.items() if "owner" in v.get("roles", []))

def post(path, payload):
    request = urllib.request.Request(
        base + path,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + owner},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as exc:
        print(f"{path} -> HTTP {exc.code}: {exc.read().decode()[:400]}", file=sys.stderr)
        raise

failed = []
for alias, expected in (("everything-http", "echo"), ("time-http", "convert_time")):
    body = post("/discover", {"alias": alias})
    names = [tool["name"] for tool in body["tools"]]
    server = body.get("server") or {}
    print(
        f"discover {alias}: protocol={body['protocol']} "
        f"server={server.get('name')}@{server.get('version')} tools={len(names)}"
    )
    if expected not in names:
        failed.append(f"{alias} does not advertise {expected}")
if failed:
    print("; ".join(failed), file=sys.stderr)
    sys.exit(1)
print("both discovery probes passed")
PY

echo "stack is up and both servers answer MCP discovery: $TOOLOPS_URL"

"$PY" - <<'PY'
import json, os, pathlib
base = os.environ["TOOLOPS_URL"].rstrip("/")
tokens = json.loads(pathlib.Path("configs/tokens.json").read_text("utf-8"))
console = next(
    token for token, entry in tokens.items()
    if isinstance(entry, dict) and entry.get("principal") == "demo-console"
)
url = f"{base}/ui?token={console}"
pathlib.Path("var/demo-url.txt").write_text(url + "\n", "utf-8")
print(f"demo console: {url}")
PY
