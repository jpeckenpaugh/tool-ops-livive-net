#!/usr/bin/env bash
# Start the gateway on loopback against a local SQLite file.
set -euo pipefail
cd "$(dirname "$0")/.."

for required in var/audit.key configs/tokens.json configs/profiles/verdict.json configs/manifests/verdict-cli.yaml; do
  if [ ! -f "$required" ]; then
    echo "missing $required — run scripts/install.sh first" >&2
    exit 1
  fi
done

exec uv run toolops-serve
