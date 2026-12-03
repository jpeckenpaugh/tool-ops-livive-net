# Stage 11 — Demo console

## Role / Purpose

Give the operator a minimal browser surface that answers three questions in one screen: is the system working, what MCP endpoints and tools are behind it, and can I watch one or two lifecycle scenarios actually run. It is a demo appliance, not a product UI and not part of the API contract.

## Inputs

- `docs/architecture.md`, `docs/api.md`
- `docker-compose.yml`, `configs/endpoints.compose.json`, `configs/manifests/*`, `configs/suites/*`
- `src/toolops/api/`, `src/toolops/registry/`, `src/toolops/adapters/`, `src/toolops/auth.py`
- `scripts/install.sh`, `scripts/compose-up.sh`
- `summaries/pm-log.md` — §Stage 11 rulings are binding

## Outputs

- `src/toolops/demo/` — router, HTML rendering, and fixed scenario actions.
- Read-only list helpers in the registry layer (tools, versions, evidence, drift) needed by the page.
- `scripts/install.sh` — ensures a `demo-console` token exists and writes `var/demo-url.txt`.
- `scripts/compose-up.sh` — prints the console URL with its token after the stack is healthy.
- `docker-compose.yml` — enables the console in the development stack.
- `tests/unit/test_demo_console.py`.
- `README.md` — a short console section.
- `summaries/11-demo-console.md`.

## Contract

1. **Gated.** The routes exist only when `TOOLOPS_DEMO_UI=1`. Otherwise they return 404. Default is off; the development scripts set it on.
2. **Server-rendered.** One HTML page at `GET /ui`. No SPA, no build step, no external assets, no CDN. Inline CSS only.
3. **Token-gated access.** `GET /ui` accepts `?token=`. The token must resolve to a principal holding the `demo-console` role. Without a valid token the page returns 401 with a short explanation, not the dashboard.
4. **The token gates the console, not each call.** Scenarios execute server-side under fixed demo principals (`demo-owner`, `demo-approver`, `demo-consumer`) so the self-approval rule is not bypassed and no real user credential is used. Audit rows record the acting principal for every call.
5. **Fixed scenarios only.** No arbitrary tool name, endpoint, or path from the browser. The only free input is an optional echo message, capped at 128 characters and passed through the normal manifest schema validation.
6. **Read paths use existing modules.** Discovery goes through the MCP adapter's `inspect`, bounded by a short timeout. A backend that is down renders as down; it does not fail the page.
7. **Mutations are real.** Scenarios write real registry rows and real audit rows. A banner states the page mutates this gateway's registry and is not the API.
8. **Idempotence.** Running "seed" twice must not corrupt the active pointer: it reuses an existing demo version when the digest matches and reports that it did.
9. **No secrets in logs.** The token is accepted from the query string or a form field, is never written to logs, and is not echoed into page content except in the copyable URL block.
10. **Boundaries.** No new JSON API, no new CLI command, no application feature changes outside the registry read helpers and the demo module. Do not commit or push.

## Scenarios

1. **Seed and activate.** Register a demo echo version against the qualified live endpoint if one is configured, evaluate it, approve it as `demo-approver`, promote to generation 1. Render each response.
2. **Invoke.** Call the active echo with a fixed or supplied message; render normalized output, resolved version, generation and request ID.
3. **Promote and roll back.** If a second approved version exists, promote it and then roll back to the first with a reason; render both transitions and the generations. If it does not exist, say so plainly instead of simulating it.

Drift is not a console scenario: the live servers have no mutation knob. The page links to `scripts/demo.sh` for the drift walkthrough.

## Acceptance checks

- `/ui` returns 404 with the flag unset and 401 without a valid token.
- With valid access the page renders gateway status, every configured endpoint with its qualified flag and live tool list, and every registered tool with active version and generation.
- Each scenario produces real state change and an audit row.
- A second "seed" reports reuse rather than creating a second active pointer.
- `uv run pytest` and `scripts/verify.sh` still pass.
- `scripts/compose-up.sh` prints a URL that opens a working page.

## Summary and handoff

Write `summaries/11-demo-console.md`: routes, gating, the token flow, scenarios, what was verified, and the demo-credential tradeoff. Report to the PM.
