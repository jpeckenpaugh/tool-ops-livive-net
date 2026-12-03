# Stage 09 · Documentation

**Delivered** on 2026-12-02. No commit has been made.

## Outputs

- `README.md` — rewritten as the entry point for the delivered system: what Tool Ops is, prerequisites, install/run, the `scripts/demo.sh` smoke check, unit and acceptance commands, the `toolops` CLI and exit-code map, status, known issues, next actions, and links to the design record.
- `summaries/09-documentation.md` — this handoff.

No file outside `README.md` was modified. The working tree also shows the PM's own edits to `summaries/pm-log.md`, made before this stage.

## What changed in README

- Removed the proposal framing: "proposed self-hosted control plane", "six decisions awaiting review", and "planned MCP integration tests / will pin and launch both servers". The design decisions are accepted (D-PM-01); the live servers are a deferred gap (D-PM-05).
- Replaced the stage-sequential "Current state" (stage 06 / stage 07 narration) with a status section.
- Corrected "concept to architecture review" to "concept to documentation" for the build workflow.
- Added prerequisites (`uv`, CPython 3.12 via `.python-version`, network for the first sync), the repo-root requirement, token provenance (`configs/tokens.json`, generated from the example), and the `inspect` consumer+owner token requirement.
- Documented the demo with a fresh database and a non-default port, and split tests into 51 unit tests versus the 62-check acceptance run.
- Fixed the CLI example so each step uses a token holding the required role; the old single-token block could not complete approve/promote because no shipped token is both owner and approver, and self-approval is refused.
- Added the known-issues and next-actions sections required by the stage contract.
- Removed the now-stale plan text from the repository guide and linked `docs/architecture.md` and `docs/verification-report.md`.

## Status recorded

**Partially verified**, per R-09.1. The recorded verified snapshot lives in `docs/verification-report.md` (R-09.2's `cf0b05c` citation stays there); the README no longer hardcodes it. Recorded exactly:

- Scenarios 1–11: 10 pass, 1 not exercised, 0 fail.
- 62 acceptance checks pass; 51 unit tests pass.
- Verified path: local `uv` + `uvicorn` with the bundled stdio MCP fixture.

The README links the full per-scenario evidence table rather than reproducing it.

## Known issues carried forward

1. Docker Compose authored but never built or run; scenario 1 not exercised (D-PM-04).
2. Live Everything and Time servers unqualified; scenarios 2, 9 and 11 use the stdio fixture (D-PM-05).
3. HTTP 504 and 429 not exercised.
4. Deprecation/revocation not implemented (no route).
5. Secret-reference resolution and retry execution not implemented.
6. CLI runner is in-process, not a separate service.
7. Memory bounding unverified on macOS; argv visible in the process table.

## Self-check

Ran from the repository root on 2026-12-02:

- `scripts/install.sh` — exit 0.
- Fresh-database smoke: `TOOLOPS_DB=var/smoke.db TOOLOPS_PORT=8098 TOOLOPS_URL=http://127.0.0.1:8098 scripts/demo.sh` — exit 0, full lifecycle including drift, rollback, Time conversion, CLI verdict and policy denial.
- `curl /healthz` on a gateway started by `scripts/run.sh` — returned healthy.
- CLI sequence from the README (`discover`, `register`, `eval`, `approve`, `promote`, `inspect`) — all exit 0 once each step uses the owner or approver token as documented. The first draft's single-token example was wrong and the README text was corrected; no code changed.
- `uv run pytest` — 51 passed.
- `scripts/verify.sh` — **exit 0** after the stage-08 harness fix: 62 checks pass, scenario 1 still not exercised. The harness now resolves the snapshot at run time (HEAD by default) and accepts `--snapshot`/`TOOLOPS_VERIFY_SNAPSHOT`; the README describes that behavior rather than a pin.

## Recommended next actions

1. Re-run `scripts/verify.sh` after functional changes and record the snapshot it resolves in the verification report.
2. Qualify the pinned Everything and Time releases and exercise discovery and invocation through Tool Ops (D-PM-05).
3. Build and run Compose, then record scenario 1 (D-PM-04).
4. Decide on deprecation/revocation, secret-reference resolution, retry execution and a separate runner service.
5. Exercise 504 and 429 once a delay knob and a rate-exhaustion path exist.

The PM commits; this stage did not.
