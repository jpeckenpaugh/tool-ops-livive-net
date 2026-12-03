# Stage 06 · Implementation

**Delivered** on 2026-12-02 against `summaries/05-architecture.md` (approved snapshot `07d2442b…`). No commit has been made. PM rulings R-06.1–06.16 and A1–A3 are applied as written where the code reaches them; deviations are listed below.

## Outputs

- `pyproject.toml`, `uv.lock`, `.python-version` (3.12) — exact pins: FastAPI 0.165, Pydantic 2.14, Uvicorn 0.55, `mcp` 2.3, PyYAML 6.0.4, jsonschema 4.26, httpx 0.29.
- `src/toolops/` — `api/`, `registry/`, `adapters/mcp/`, `adapters/cli/`, `runner/`, `evals/`, `policy/`, `audit/`, `monitoring/`, plus settings, canonical JSON and manifest modules.
- `migrations/001_init.sql`; `configs/` (endpoints, tokens example, CLI profile example, suites, manifests); `scripts/install.sh`, `run.sh`, `demo.sh`, `demo.py`.
- `tests/fixtures/mcp_stdio_fixture.py` (`echo`, `convert_time`), `tests/fixtures/bin/verdict.py`, `tests/unit/`.
- `docs/api.md` — the fixed R-06.1 route table and payloads.
- `Dockerfile`, `docker-compose.yml` (packaging only).
- README: current state and local commands updated; stage 09 owns the final close-out.

## Start command

```sh
scripts/install.sh   # uv sync + generated audit key, tokens, profile, rendered manifest
scripts/run.sh       # uv run toolops-serve, 127.0.0.1:8080 (TOOLOPS_HOST/PORT override)
```

`scripts/install.sh` generates `var/audit.key`, `configs/tokens.json`, `configs/profiles/verdict.json` and `configs/manifests/verdict-cli.yaml`; all are gitignored. `scripts/run.sh` refuses to start without them.

## Verified

All commands below ran on this host on 2026-12-02.

- **Startup and health** — `scripts/run.sh` served `GET /healthz` → `{"status":"ok"}`.
- **Full lifecycle** — `scripts/demo.sh` on a fresh `var/toolops.db` passed end to end: register echo v1 → evaluate (compatibility, golden, two negative checks, latency: all passed) → approve as `bob` → promote generation 0→1 → invoke `{"message":"blue"}` returned version/gen 1; register echo v2 on `fixture-b` → evaluate/approve/promote generation 1→2 → invoke returned v2/gen 2; perturbing `var/fixture-b.txt` and evaluating the active v2 returned `failed` and wrote a `golden_regression` drift finding on v2/gen 2; rollback with expected generation 1 was refused `409 stale_generation`; rollback to v1 with expected generation 2 and a reason moved to v1/gen 3 and the next call returned v1/gen 3; convert-time registered, evaluated (09:00 UTC → 18:00 Asia/Tokyo), approved, promoted and invoked; the CLI verdict tool registered, evaluated, approved, promoted and returned `200` with `verdict: "unfavorable"`; a schema-valid but profile-forbidden value returned `403 policy_denied` with request ID, version and generation; `/metrics` exposed counters.
- **Audit evidence** — queried SQLite after the demo: 5 transitions, 6 invocation attempts (5 completed, 1 rejected `policy_denied`), 1 drift finding, 4 approvals, 11 evidence rows (evaluations, promotion probes, rollback probe). Attempt rows contain a keyed HMAC of canonical input only; no raw input/output column exists.
- **Error mapping over HTTP** — `401 unauthenticated` (no token), `404 unknown_tool`, `409 inactive_version_pin` (requested v2 while v1 active, with resolved version/gen), `403 policy_denied`, `403 forbidden` (role), and `503 backend_unavailable` from a second gateway instance pointed at an endpoint config with a missing binary (request ID and version present).
- **Unit tests** — `uv run pytest` → 14 passed. Includes the MCP adapter discovered and invoked through the stdio fixture (`echo`, `convert_time`), manifest duplicate-key/unknown-key/projection rejection, CLI policy denial with `Popen` monkeypatched to prove zero spawns, allowed CLI execution, and process-group kill on timeout.

## Deviations from the contract

1. **Admin route table** is declared in `docs/api.md`; the architecture named commands, not paths (R-06.1).
2. **CLI runner is in-process**, not a separate authenticated service (R-06.15). Compose declares a `runner` service under the `runner-future` profile as packaging scaffolding only; it implements no runner API.
3. **MCP protocol pin** is `2025-11-25`, the version negotiated by `mcp==2.3.0` with the fixture, not the placeholder `2026-07-28`.
4. **Digest scope** freezes the binding alias name, CLI profile digest/revision and expected MCP protocol/schema digest, not the endpoint's live command/URL. Changing an alias does not reopen an approval; the promotion/rollback probe and periodic sampler detect behavior. The architecture's "freeze resolved non-secret configuration" would have made endpoint edits an approval-breaking event.
5. **Extra error codes** beyond the architecture's list, all within its status mapping: `backend_process_failed`, `protocol_error`, `tool_execution_error`, `tool_not_found`, `admission_failed`, `invalid_request`, `self_approval`, `not_an_approver`, `not_evaluated`, `unknown_suite`, `not_previously_active`.
6. `GET /tools/{name}` returns `200` with `active: null` when no pointer exists; only `404 unknown_tool` is reserved for an unregistered name.
7. No disable/deprecate route, because R-06.1 has none; version status supports `deprecated`/`revoked` in storage but nothing sets them.
8. Drift is recorded both by the periodic sampler (default 300 s, `TOOLOPS_PROBE_INTERVAL`) and on demand when evaluating the active version fails a golden. D5 requires the sampler; the on-demand path makes scenario 9 testable without waiting.
9. MCP `discover` is exposed as `POST /discover {alias}` and requires the `owner` role.
10. CLI nonzero exit maps to `502 backend_process_failed`; projection/schema failures map to `502 backend_invalid_output`.

### Audit fix · self-contained demo

`scripts/demo.sh` now probes `/healthz` first. If no gateway answers, it starts `scripts/run.sh` in the background, waits up to 30 s for readiness, runs the demo, then stops only the server it started and propagates the demo's exit code. An already-running gateway is reused and left running. Verified with no server and an empty `var/toolops.db`: demo exit 0, port 8080 free afterwards, no `toolops-serve`/`uvicorn` process. The reuse path also exited 0 with the original listening PID unchanged. No application code changed.

`not_an_approver` now returns 403 with the code unchanged; `self_approval` remains 409, and `docs/api.md` records the rationale. Covered by `tests/unit/test_approval_errors.py`.

## Known gaps

- **D-PM-04** — Docker daemon unavailable. `Dockerfile` and `docker-compose.yml` are authored but never built or run. Compose parity is unverified.
- **D-PM-05** — Everything and Time are configured as HTTP aliases (`everything-http`, `time-http`) but neither has been started, pinned or qualified. HTTP/Streamable transport is implemented and untested; the gated path is the stdio fixture.
- **Not implemented**: secret-reference resolution (`secret_refs` is validated but no secret is injected), retry execution (the field is validated; every shipped manifest sets 0), 30-day audit retention, deprecation/revocation, and a separate runner service.
- **Not exercised at runtime**: `429 quota_exceeded` (rate budget is 60/min; no test exhausts it), HTTP `504` (only the runner timeout unit test covers deadline behavior), periodic positive drift detection (the on-demand path and the sampler's negative case ran), self-approval refusal via HTTP (no seeded token holds both owner and approver roles).
- **Sandbox claim** stays at rlimits + process group + minimal environment. `RLIMIT_AS`/cgroup memory bounding is not enforced on macOS; recorded as unverified per R-06.16. CLI argument values are visible in the process table, as with any argv-based launch.

## Handoff notes

- Stage 07 consumes `docs/api.md`; promotion/rollback bodies need `version` plus `expected_generation` (current generation, 0 for first activation).
- Stage 08 needs a fresh `var/toolops.db` (the demo and generation assertions assume generation 0 at start) and can simulate backend change by writing `var/fixture-b.txt`; the demo removes that file on success.
- Evidence kinds are `evaluation`, `promotion_probe`, `rollback_probe` (A3). `GET .../versions/{version}` returns evidence, approvals, active pointer and drift.
