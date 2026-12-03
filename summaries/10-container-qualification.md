# Stage 10 · Container qualification

**Delivered** on 2026-12-03. No commit has been made. Scope and rulings: stage contract and R-10.1–R-10.16.

## Pins and digests

| Artifact | Pin |
|---|---|
| Gateway base | `python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016` |
| Time base | same digest |
| Everything base | `node:20-bookworm-slim@sha256:2cf067cfed83d5ea958367df9f966191a942351a2df77d6f0193e162b5febfc0` |
| Everything | `@modelcontextprotocol/server-everything@2.4.0`, `streamableHttp`, `HOST=0.0.0.0`, `PORT=3001`, path `/mcp` |
| Time | `mcp-server-time==2026.11.27` (stdio) through `mcp-proxy==0.15.2`, port 3002, path `/mcp` |
| `uv` | 0.13.1 |
| Gateway `mcp` | 2.3.0 (client); proxy venv `mcp` 1.30.0 |
| Built images | gateway `sha256:e185971dbab2f84b1f69b8b4320c72c02d53b479acac19840cb2f9e52cec95a2`, everything `sha256:c8c509db2463637b2d177e141334e667fe43f7087cca9c04d722be0b4d215d23`, time `sha256:921144465bb77365bf8db3851ea07d4e273e6cd1f3d399f2bfd54f76d7049e0a` |

Confirmed in-image: Everything 2.4.0; mcp-server-time 2026.11.27; mcp-proxy 0.15.2; uv 0.13.1; gateway mcp 2.3.0.

## Topology

`docker-compose.yml` (project `toolops-stage10`): `gateway` builds the repository root; `everything` and `time` build `docker/everything/` and `docker/time/`. Gateway publishes `127.0.0.1:8080`, runs `TOOLOPS_HOST=0.0.0.0`, mounts `configs/endpoints.compose.json` read-only through `TOOLOPS_ENDPOINTS`, and reaches `http://everything:3001/mcp` and `http://time:3002/mcp` over the default Compose network. It `depends_on` both services being healthy. State lives in the named volume `toolops-data`; tokens and audit key are Compose secrets (no literals, no image layers).

Readiness (R-10.15): both MCP healthchecks POST a JSON-RPC `initialize` with `Accept: application/json, text/event-stream`, parse JSON or SSE, require a `protocolVersion`, and end the session they opened. The gateway healthcheck keeps `/healthz`.

## What ran

- `scripts/compose-up.sh`: generate runtime secrets when missing (via `scripts/install.sh`), build, `up -d --wait`, host `/healthz`, then discovery of both aliases with an owner token.
- `scripts/compose-verify.sh`: cold start, discovery, register → evaluate → approve → promote → invoke for `echo-live` (Everything) and `convert-time-live` (Time), Compose-DNS proof, `down` + `up` on the same volume, then `down --volumes` with leftover checks.
- Cold-copy run: `git clone` of HEAD overlaid with the uncommitted stage-10 working tree, no `configs/tokens.json`, no `var/audit.key`, no volume, `scripts/compose-verify.sh` → **exit 0**.
- `uv run --frozen pytest` → **53 passed** (51 existing + 2 new regression tests).

## Results

- Both servers healthy through real `initialize` handshakes; both discovery probes passed: `everything-http` protocol 2025-11-25, `mcp-servers/everything@2.4.0`, 16 tools; `time-http` protocol 2025-11-25, `mcp-time@2026.11.27`, 3 tools.
- Live echo: evaluated passed (compatibility, golden `Echo: blue`, two negatives, latency), approved, promoted generation 0→1, invoked `{"message":"Echo: blue"}`.
- Live convert_time: evaluated passed, promoted 0→1, invoked with 09:00 UTC → `2026-12-03T18:00:00+09:00`, `target_timezone=Asia/Tokyo`.
- Network proof: gateway resolves `everything`→192.168.147.3 and `time`→192.168.147.2; `127.0.0.1:3001` is unreachable from the gateway. Healthcheck output captured in `var/stage10/health-*.json` reports `ready: MCP 2025-11-25` for both MCP services.
- Persistence: after `docker compose down` and a fresh `up` on the same volume, the active pointer was still `echo-live` v1.0.0 generation 1 and a post-restart invocation returned `Echo: after-restart`.
- Teardown: `down --volumes`; no containers, networks or volumes remain. Evidence in `var/stage10/` (gitignored).

## Findings and deviations

1. **Adapter defects fixed under R-10.12** (pre-authorized class): the negotiation mapper used the non-existent `types.McpError`, so protocol errors were misreported as `backend_unavailable`; and `tools/call` read `is_error` without checking the result type, so a `types.Result` would raise `AttributeError`. Fixes are surgical; regression tests `tests/unit/test_mcp_adapter_defects.py` prove `MCPError → protocol_error` and a non-`CallToolResult` → `BackendInvalidOutput(protocol_error)`. No handshake widening was needed — both peers negotiate 2025-11-25.
2. **Time bridge configuration defect:** `mcp-proxy` answered the gateway's `Host: time:3002` with `421`; fixed by pinning `--allowed-host time:3002` in the Time image.
3. **Two virtualenvs in the Time image:** `mcp-server-time 2026.11.27` requires `mcp>=2.3,<3`; `mcp-proxy 0.15.2` requires `mcp<2,>=1.30`. They cannot share one environment; the bridge execs the pinned stdio server.
4. **Everything engines mismatch:** 2.4.0 declares `node>=24`; the contract-mandated `node:20-bookworm-slim` runs the pinned release and all exercised tools. Recorded as a risk, not hidden.
5. **Registry names:** live bindings are `echo-live` and `convert-time-live`. Promotion probes use the suite named after the Tool Ops tool, so naming the live tool `echo` would force the fixture suite `echo` to change and break scenario 9's instrument (R-10.4). Suites are `echo-live.json` and `convert-time-live.json`.
6. **Projection/schema facts from live discovery:** Everything's `echo` returns text only (`Echo: <message>`), so the projection is `message: text`; Time returns a structured `source`/`target` object, so the projection is `time: target.datetime`, `*_timezone: *.timezone`. The advertised Time schema has no `$schema`, which Tool Ops rejects; the manifest adds the 2020-12 dialect (the server schema is otherwise unchanged) and binds the discovered digest.
7. **Compose secret modes:** Compose v5.5.0 warns that secret `uid`/`gid`/`mode` are unsupported, but `/run/secrets/*` resolve as `toolops:toolops`, `0600`, readable by UID 10001. No token or audit key appears in an image (`docker history` and in-image checks returned none); `.dockerignore` excludes them.
8. **Clean-clone evidence caveat:** nothing is committed, so the clean copy is a HEAD clone plus the stage-10 working-tree diff and untracked files. `compose-up.sh` generated secrets in it and the build was fresh.
9. **Network dependency (R-10.2):** the default stack pulls two base images, npm (`server-everything`) and PyPI (`mcp-server-time`, `mcp-proxy`, gateway dependencies) at build time. Cold start fails without network; this is a documented dependency, not a defect.

## Post-audit correction

Updated `docs/verification-report.md` Counts/Limitations to match its stage-10 rows and reworded `scripts/verify.sh`'s final line to point scenario 1 at `compose-verify.sh`; confirmed 53 pytest tests, 64 acceptance checks (exit 0) and an independent `compose-verify.sh` exit 0.

## Handoff
README's status text still describes Compose and live servers as unqualified; the PM's documentation revision owns that. Host `configs/endpoints.json`, `concept.md`, `docs/architecture.md`, `references/` and the fixture manifests are untouched. `docker compose down --volumes` leaves nothing behind; the only residue is `var/stage10/` evidence.
