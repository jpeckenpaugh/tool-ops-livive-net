#!/usr/bin/env bash
# Install local runtime state. No secrets are committed; generated files are ignored.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
TOKENS_ONLY=0
if [ "${1:-}" = "--tokens-only" ]; then
  TOKENS_ONLY=1
fi

if [ "$TOKENS_ONLY" -eq 0 ]; then
  uv sync
fi
mkdir -p var/cli-work configs/profiles configs/manifests
chmod +x tests/fixtures/bin/verdict.py

if [ ! -s var/audit.key ]; then
  python3 -c 'import pathlib, secrets; pathlib.Path("var/audit.key").write_text(secrets.token_hex(32) + "\n")'
  chmod 600 var/audit.key
fi

if [ ! -f configs/tokens.json ]; then
  cp configs/tokens.example.json configs/tokens.json
  chmod 600 configs/tokens.json
fi

# Idempotently ensure the four demo-console credentials (R-11.12). Existing
# entries are reused by principal so repeated installs do not rotate the URL.
python3 - <<'PY'
import json
import os
import secrets
from pathlib import Path

path = Path("configs/tokens.json")
tokens = json.loads(path.read_text("utf-8"))
if not isinstance(tokens, dict):
    raise SystemExit("configs/tokens.json must contain a JSON object")

DEMO = {
    "demo-console": {"roles": ["demo-console"], "scopes": []},
    "demo-owner": {
        "roles": ["owner", "consumer"],
        "scopes": ["fixture.echo", "time.read", "verdict.value"],
    },
    "demo-approver": {
        "roles": ["approver", "consumer"],
        "scopes": ["fixture.echo", "time.read", "verdict.value"],
    },
    "demo-consumer": {
        "roles": ["consumer"],
        "scopes": ["fixture.echo", "time.read", "verdict.value"],
    },
}

by_principal = {
    entry.get("principal"): token
    for token, entry in tokens.items()
    if isinstance(entry, dict)
}
changed = False
for principal, spec in DEMO.items():
    token = by_principal.get(principal)
    if not token:
        token = "tok_" + principal + "_" + secrets.token_urlsafe(18)
        changed = True
    entry = {"principal": principal, "roles": spec["roles"], "scopes": spec["scopes"]}
    if tokens.get(token) != entry:
        tokens[token] = entry
        changed = True

if changed:
    path.write_text(json.dumps(tokens, indent=2, sort_keys=True) + "\n", "utf-8")
os.chmod(path, 0o600)

console = next(
    token for token, entry in tokens.items()
    if isinstance(entry, dict) and entry.get("principal") == "demo-console"
)
host = os.environ.get("TOOLOPS_HOST", "127.0.0.1")
if host in {"", "0.0.0.0", "::"}:
    host = "127.0.0.1"
url = f"http://{host}:{os.environ.get('TOOLOPS_PORT', '8080')}/ui?token={console}"
Path("var").mkdir(exist_ok=True)
Path("var/demo-url.txt").write_text(url + "\n", "utf-8")
print(f"demo console: {url}")
PY

if [ "$TOKENS_ONLY" -eq 0 ]; then
uv run python - <<'PY'
import json
from pathlib import Path

from toolops.canonical import sha256_hex

root = Path.cwd()
template = json.loads((root / "configs/profiles/verdict.example.json").read_text("utf-8"))
rendered = json.loads(json.dumps(template).replace("__REPO_ROOT__", str(root)))
profile_path = root / "configs/profiles/verdict.json"
profile_path.write_text(json.dumps(rendered, indent=2, sort_keys=True) + "\n", "utf-8")
digest = sha256_hex(rendered)

manifest_template = (root / "configs/manifests/verdict-cli.example.yaml").read_text("utf-8")
(root / "configs/manifests/verdict-cli.yaml").write_text(
    manifest_template.replace("__PROFILE_DIGEST__", digest), "utf-8"
)
print(f"verdict CLI profile digest: {digest}")
PY
fi

echo "Tool Ops installed. Start the gateway with scripts/run.sh"
