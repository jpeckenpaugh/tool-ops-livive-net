#!/usr/bin/env python3
"""MCP readiness probe for the Time bridge: initialize, not a TCP check (R-10.15)."""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:3002/mcp"
REQUEST = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-11-25",
        "capabilities": {},
        "clientInfo": {"name": "toolops-healthcheck", "version": "1"},
    },
}
HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream",
}


def fail(message: str) -> None:
    print(f"not ready: {message}", file=sys.stderr)
    raise SystemExit(1)


def parse(text: str) -> dict | None:
    candidates = [
        line[5:].strip() for line in text.splitlines() if line.startswith("data:")
    ]
    candidates.append(text.strip())
    for candidate in candidates:
        if not candidate:
            continue
        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict) and parsed.get("result"):
            return parsed
    return None


request = urllib.request.Request(
    URL, data=json.dumps(REQUEST).encode(), headers=HEADERS, method="POST"
)
try:
    with urllib.request.urlopen(request, timeout=5) as response:
        session_id = response.headers.get("mcp-session-id")
        body = response.read().decode("utf-8", "replace")
except (urllib.error.URLError, TimeoutError, OSError) as exc:
    fail(type(exc).__name__)

payload = parse(body)
if payload is None:
    fail("no JSON-RPC result in initialize response")
protocol = (payload.get("result") or {}).get("protocolVersion")
if not isinstance(protocol, str):
    fail("initialize result carries no protocolVersion")

if session_id:
    try:
        cleanup = urllib.request.Request(
            URL,
            headers={**HEADERS, "Mcp-Session-Id": session_id},
            method="DELETE",
        )
        urllib.request.urlopen(cleanup, timeout=2).close()
    except Exception:  # noqa: BLE001 - cleanup is best-effort
        pass

print(f"ready: MCP {protocol}")
