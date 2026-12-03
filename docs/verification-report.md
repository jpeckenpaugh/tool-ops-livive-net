# Stage 08 verification report

**Verified snapshot:** `924493888d58858a0dfc9be3584c709e014fd18c` (final PM acceptance run, resolved from HEAD at run time; earlier stage runs verified `08cf2a1` and `d442d03`)
**Date:** 2026-12-02
**Authority:** concept §10 scenarios, feature briefs, D-PM-04, D-PM-05, and PM rulings R-08.1–R-08.11. Where the architecture acceptance trace or a brief conflicts with D-PM-04/D-PM-05, the PM rulings govern.
**Runner:** `scripts/verify.sh` (exit 0 on the final run)
**Evidence root:** `var/verify08/` (gitignored)

## Method

`scripts/verify.sh` starts its own gateway on `127.0.0.1:8095` and a second sampler gateway on `127.0.0.1:8096`, each with a throwaway database under `var/verify08/`, then stops only those processes. Scenario 11 runs from a real clone in `var/verify08/clean/` on port 8097. The suite ran in four phases: unit tests, scenarios 2–8 and 10, scenario 9 periodic sampler, and scenario 11.

Evidence per check: `request.json` (bearer tokens never written; invocation inputs and manifest text stored as SHA-256 digests), `response.json` (gateway bodies), `audit.json` (matching `invocation_attempts` rows and relevant query rows), `metrics.txt` (filtered exposition), `node.txt`, `notes.txt`, and `result.txt`. JUnit XML: `var/verify08/junit-unit.xml`, `junit-scenarios.xml`, `junit-sampler.xml`, `junit-clone.xml`. Run totals: `var/verify08/summary.json`.

## Results

| # | Requirement / brief | Method | Evidence | Result | Notes |
|---|---|---|---|---|---|
| 1 | Reproduce locally; brief 07 | Stage 10: cold `scripts/compose-up.sh` from a clean working-tree copy with no tokens, audit key or volume; Compose healthchecks, then `POST /discover` for both live servers | `var/stage10/clone/` | **Pass (stage 10)** | Stack reached healthy; both `initialize` handshakes and discovery probes passed. Requires npm and PyPI at build time (R-10.2). Teardown left no containers, networks or volumes. |
| 2 | Register an MCP-backed version; brief 01 | Stage 10: `POST /discover` on live `everything-http`, then register the echo manifest with the advertised schema and digest | `var/stage10/clone/discovery-everything-http.json`, `var/stage10/clone/lifecycle-echo-live.json` | **Pass (stage 10)** | Everything 2.4.0, native `streamableHttp`, protocol 2025-11-25, 16 tools. Live binding registered as `echo-live` so the fixture suite `echo` stays available for scenario 9. |
| 3 | Register a CLI version through an allowlisted adapter; brief 01 | Register the `verdict` profile manifest; inspect the CLI binding; submit a manifest with a mismatched profile digest | `var/verify08/s03-cli-registration/allowlisted-profile/` | **Pass** | Tampered digest returns `422 invalid_input` before registration. |
| 4 | Run contract and golden-case evaluations; brief 02 | Evaluate echo; compare check list, suite revision, digest and stored evidence row | `var/verify08/s04-evaluation/contract-golden-evidence/` | **Pass** | Checks: compatibility, golden:blue, two negatives, latency budget. Evidence binds suite and policy revisions to the manifest digest. |
| 5 | Reject a failing candidate or unsafe CLI; brief 02 | Pass, then fail a controlled golden by perturbing `fixture-b`; attempt promotion; reject with reason; invoke a profile-forbidden CLI value | `var/verify08/s05-rejection-and-unsafe-cli/failed-eval-and-policy-denial/` | **Pass** | Failing run blocks promotion (`409 not_approved`). Denial is `403 policy_denied` with request ID, version and generation. Zero-spawn proof: `tests/unit/test_cli_safety.py::test_policy_denial_never_calls_popen`, JUnit `var/verify08/junit-unit.xml`. |
| 6 | Promote an approved version; brief 03 | Approve the passing run, promote to generation 1, then race two promotions of v2 with expected generation 1; also exercise self-approval and approver-list refusals over HTTP (R-08.4) | `var/verify08/s06-promotion/race-and-authorization/` | **Pass** | Race produced exactly one `200` and one `409 stale_generation`; pointer ended at v2/generation 2. Self-approval `409`; non-listed approver `403 not_an_approver`. |
| 7 | Invoke the active binding; brief 04 | Invoke by name; request an inactive pin; request an unknown version | `var/verify08/s07-invocation/normalized-response-and-pin/` | **Pass** | Success carries request ID, resolved version and generation. Inactive pin is `409 inactive_version_pin` with version/generation; `docs/api.md` marks `request_id` optional on errors, so its absence is recorded, not failed. |
| 8 | Show audit logs and metrics; brief 05 | Join completed, `policy_denied`, `invalid_input` and `backend_unavailable` calls by request ID; read `/metrics`; scan the registry file for bearer tokens | `var/verify08/s08-audit-metrics/three-outcomes/` | **Pass** | Outcomes stay distinct (`200` completed, `200` unfavorable verdict, `403` policy denial, `422` invalid input, `503` backend unavailable). Metrics expose outcome counts, verdict count, latency histogram and drift counter. No token bytes in the registry. 504 is not exercised (R-08.7). |
| 9 | Detect backend drift; brief 05 | On demand: change the fixture result without changing the schema, evaluate the active version, inspect the drift finding. Periodically: dedicated gateway with `TOOLOPS_PROBE_INTERVAL=2` | `var/verify08/s09-drift/on-demand-golden-regression/`, `var/verify08/s09-drift/periodic-sampler/` | **Pass** | Both paths record `golden_regression`/`periodic_golden_regression` at generation 2/1 with the expected literal and an observed hash. Periodic finding has no evidence row (`evidence_id: null`). Keeps its fixture basis in stage 10: neither live server offers a mutation knob (R-10.4). |
| 10 | Roll back to a prior approved version; brief 06 | Roll back to v1 with expected generation 2 and a reason; invoke; attempt a rollback to v2 whose live probe must fail | `var/verify08/s10-rollback/pointer-history-and-failed-probe/` | **Pass** | Pointer moved to v1/generation 3 and the next call resolved v1/g3. Failed target probe returned `409 probe_failed` and left the route intact. Transition history: v1→v2→v1. |
| 11 | Reproduce the lifecycle from a clean checkout; brief 07 | Stage 10: clean working-tree copy with no secrets or volume, `scripts/compose-verify.sh` builds the stack and runs discover → register → evaluate → approve → promote → invoke for both live servers, then restarts and tears down | `var/stage10/clone/` | **Pass (stage 10)** | Echo returned `Echo: blue`; convert_time returned `2026-12-03T18:00:00+09:00` for 09:00 UTC → Asia/Tokyo. Active pointer and a post-restart invocation survived `docker compose down`/`up` on the same volume. |

## Stage 10 addendum · live containers

**Date:** 2026-12-03. **Runner:** `scripts/compose-up.sh`, `scripts/compose-verify.sh`. **Evidence:** `var/stage10/`.

Pins and digests:

| Artifact | Pin / digest |
|---|---|
| Gateway base | `python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016` |
| Everything base | `node:20-bookworm-slim@sha256:2cf067cfed83d5ea958367df9f966191a942351a2df77d6f0193e162b5febfc0` |
| Time base | the same `python:3.12-slim` digest |
| Everything | `@modelcontextprotocol/server-everything@2.4.0`, native `streamableHttp`, `/mcp`, port 3001 |
| Time | `mcp-server-time==2026.11.27` (stdio) via `mcp-proxy==0.15.2`, `/mcp`, port 3002 |
| `uv` | 0.13.1 |
| Gateway `mcp` client | 2.3.0; negotiated protocol 2025-11-25 with both peers |
| Built images | `toolops-gateway:stage10` `sha256:e185971d…`, `toolops-everything:stage10` `sha256:c8c509db…`, `toolops-time:stage10` `sha256:92114446…` (rebuilds produce new layer IDs; base digests above are the durable pins) |

What ran: cold build and `up --wait`; MCP `initialize` healthchecks for both services; discovery of `everything-http` and `time-http`; live lifecycle for `echo-live` and `convert-time-live` (evaluate, approve, promote generation 1, invoke); Compose DNS proof (service names resolve to distinct 192.168.147.x addresses, no loopback listener); `down`/`up` on the same volume with the active pointer intact; `down --volumes` with no leftovers. Then the same script from a clean working-tree copy with no secrets, no volume and a fresh build: exit 0.

Defects fixed under R-10.12 (with regression tests in `tests/unit/test_mcp_adapter_defects.py`): the negotiation mapper referenced the non-existent `types.McpError`, hiding protocol errors as backend failures, and `tools/call` read `is_error` without checking for a non-`CallToolResult` result. No handshake widening was needed. One configuration defect was found and fixed in the Time image: `mcp-proxy` rejected the Compose `Host: time:3002` header with `421` until `--allowed-host time:3002` was added.

Observations: (1) Everything 2.4.0 declares `engines.node >= 24` while the mandated `node:20` base runs the pinned release and all exercised tools; recorded as a risk. (2) `mcp-server-time` requires `mcp>=2.3` and `mcp-proxy` requires `mcp<2`, so the Time image holds two virtualenvs. (3) Compose warns that secret `uid`/`gid`/`mode` are unsupported, but the mounted files resolve as `toolops:toolops`, `0600`, readable by UID 10001. (4) Tokens and audit key are absent from every image layer (`docker history`, in-image checks); `.dockerignore` excludes them. (5) Clean-clone evidence used a clone of HEAD overlaid with the uncommitted stage-10 working tree, because nothing is committed. (6) Network at build time (npm, PyPI, base images) is required by R-10.2.

## Counts

- Concept scenarios 1–11: **11 pass, 0 not exercised, 0 fail.** Scenario 1 is evidenced by `scripts/compose-verify.sh` (cold Compose run with live MCP servers), not by the fixture acceptance harness.
- Executable checks: **53 pytest tests** (`uv run pytest`: unit coverage plus the two R-10.12 adapter regressions) and **64 acceptance checks** (`scripts/verify.sh`: scenarios 2–11, the periodic sampler and the clean-clone demo). These are separate suites and are not summed here. On top of both, `scripts/compose-verify.sh` passed as an independent cold run (exit 0).
- Application defects found and fixed under R-10.12: the dead `types.McpError` negotiation branch, which misreported protocol errors as `backend_unavailable`, and the unchecked non-`CallToolResult` path in `tools/call`. Both carry regression tests in `tests/unit/test_mcp_adapter_defects.py`.

## Limitations and observations

- **Not exercised:** HTTP `504 deadline_exceeded` (no delay knob in the fixture; R-08.7) and `429 quota_exceeded` (not an acceptance scenario).
- **Not implemented:** deprecation/revocation, secret-reference resolution, retry execution, and a separate runner service (the runner stays in-process).
- **Unverified:** memory bounding on macOS; the claim remains rlimits plus process group.
- **Risk:** Everything 2.4.0 declares `engines.node >= 24` while the mandated `node:20` base runs the pinned release and all exercised tools.
- **Dependency:** the default stack pulls npm, PyPI and both base images at build time, so cold start needs network (R-10.2).
- **Observed, not failed:** the `409 inactive_version_pin` envelope omits `request_id`; `docs/api.md` marks error `request_id` optional. Schema violations surface as the `invalid_input` outcome class rather than a separately named validation counter.
- Evidence redaction: no tokens, secrets, manifest text or raw invocation inputs are stored; inputs and manifests appear only as digests.
