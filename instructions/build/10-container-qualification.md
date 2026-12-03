# Stage 10 — Container qualification and live MCP integration

## Role / Purpose

Make the Compose deployment real and qualify the two upstream MCP servers over Streamable HTTP. This closes concept scenario 1 and replaces fixture-only evidence for the MCP interchangeability paths with live-server evidence. It is an integration and qualification stage: no new product features.

## Inputs

- `docs/architecture.md` — interfaces, adapter contract, walkthrough 2
- `environment-notes.md` — proposed Compose topology
- `Dockerfile`, `docker-compose.yml` (currently packaging-only, never built)
- `configs/`, including `configs/endpoints.json`
- `src/toolops/adapters/mcp/` — the HTTP transport path exists but is untested
- `summaries/06-implementation.md` … `summaries/09-documentation.md`
- `summaries/pm-log.md` — §Stage 10 rulings are binding

## Outputs

- `Dockerfile` and any additional Dockerfiles — gateway, Everything, Time.
- `docker-compose.yml` — gateway plus two live MCP services, pinned, healthchecked, with dependency ordering.
- `configs/endpoints.compose.json` — service-name aliases mounted into the gateway.
- Manifests for the live tools (echo, convert_time) with their discovered schemas and output projections.
- `scripts/compose-up.sh`, `scripts/compose-verify.sh` — bring the stack up, wait for readiness and both discovery probes, exercise the lifecycle, tear down.
- `docs/verification-report.md` — rows 1, 2 and 11 updated with live evidence; row 9 keeps its fixture basis with the reason recorded.
- `summaries/10-container-qualification.md`.

## Contract

1. **Minimal base images only.** `python:3.12-slim` for the gateway and Time, `node:20-bookworm-slim` for Everything (already local). No other base images.
2. **Exact pins, recorded.** `@modelcontextprotocol/server-everything@2.4.0`, `mcp-server-time==2026.11.27`, `mcp-proxy==0.15.2`, the `uv` version, and every image digest. A floating tag is a defect.
3. **Transports.** Everything runs its native `streamableHttp`. Time is stdio and is bridged to Streamable HTTP by `mcp-proxy`. Do not alter the MCP adapter's protocol path unless you find a real defect; report it to the PM first.
4. **No new surface.** The in-process runner stays. No new routes, no new commands, no application feature changes.
5. **No secrets in images or Compose.** Tokens and the audit key remain mounted files.
6. **Cold start works.** From a clean clone with an empty volume, `scripts/compose-up.sh` reaches a healthy gateway and both discovery probes without manual steps.
7. **Network is a documented dependency.** The default stack pulls npm and PyPI packages, so scenario 1 now depends on network availability at build time. Record this in the report rather than hiding it.
8. **Do not claim what you did not run.** If a service is healthy but discovery fails, that is a failure, not a pass.

## Verification requirements

- `docker compose up` to healthy, then `GET /healthz` through the published port.
- Discovery of **both** live servers through Tool Ops with an owner token.
- Register, evaluate, approve, promote and invoke live `echo` on Everything, and live `convert_time` on Time (09:00 UTC → 18:00 Asia/Tokyo).
- Confirm the gateway reaches the servers over the Compose network, not host loopback.
- Confirm image digests and package versions match the pins.
- Tear down cleanly; leave no containers, networks or volumes behind except a documenting note.

## What NOT to do

- Do not add features to make integration pass.
- Do not fall back to the stdio fixture for a scenario you claimed as live.
- Do not use `latest` tags.
- Do not bake tokens into an image layer.
- Do not commit or push.

## Summary and handoff

Write `summaries/10-container-qualification.md`: the pins and digests, the Compose topology, what ran, what passed, what failed, and the network dependency. Report completion to the PM.
