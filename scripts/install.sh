#!/usr/bin/env bash
# Install local runtime state. No secrets are committed; generated files are ignored.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"

uv sync
mkdir -p var/cli-work configs/profiles configs/manifests
chmod +x tests/fixtures/bin/verdict.py

if [ ! -s var/audit.key ]; then
  uv run python -c 'import pathlib, secrets; pathlib.Path("var/audit.key").write_text(secrets.token_hex(32) + "\n")'
  chmod 600 var/audit.key
fi

if [ ! -f configs/tokens.json ]; then
  cp configs/tokens.example.json configs/tokens.json
  chmod 600 configs/tokens.json
fi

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

echo "Tool Ops installed. Start the gateway with scripts/run.sh"
