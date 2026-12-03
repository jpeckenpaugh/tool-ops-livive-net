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
| 1 | Reproduce locally; brief 07 | Compose start from a clean clone | `var/verify08/s01-compose/` | **Not exercised** | Blocker: Docker daemon unavailable (D-PM-04). The local `uv` start is evidenced under scenario 11. |
| 2 | Register an MCP-backed version; brief 01 | `POST /discover` on `fixture-a`, then register the committed echo manifest and inspect its draft digest | `var/verify08/s02-mcp-registration/discovery-and-draft/` | **Pass** | Discovery listed `echo` and `convert_time` with schema digests. Qualified stdio fixture only. Everything is configured but unqualified (D-PM-05). |
| 3 | Register a CLI version through an allowlisted adapter; brief 01 | Register the `verdict` profile manifest; inspect the CLI binding; submit a manifest with a mismatched profile digest | `var/verify08/s03-cli-registration/allowlisted-profile/` | **Pass** | Tampered digest returns `422 invalid_input` before registration. |
| 4 | Run contract and golden-case evaluations; brief 02 | Evaluate echo; compare check list, suite revision, digest and stored evidence row | `var/verify08/s04-evaluation/contract-golden-evidence/` | **Pass** | Checks: compatibility, golden:blue, two negatives, latency budget. Evidence binds suite and policy revisions to the manifest digest. |
| 5 | Reject a failing candidate or unsafe CLI; brief 02 | Pass, then fail a controlled golden by perturbing `fixture-b`; attempt promotion; reject with reason; invoke a profile-forbidden CLI value | `var/verify08/s05-rejection-and-unsafe-cli/failed-eval-and-policy-denial/` | **Pass** | Failing run blocks promotion (`409 not_approved`). Denial is `403 policy_denied` with request ID, version and generation. Zero-spawn proof: `tests/unit/test_cli_safety.py::test_policy_denial_never_calls_popen`, JUnit `var/verify08/junit-unit.xml`. |
| 6 | Promote an approved version; brief 03 | Approve the passing run, promote to generation 1, then race two promotions of v2 with expected generation 1; also exercise self-approval and approver-list refusals over HTTP (R-08.4) | `var/verify08/s06-promotion/race-and-authorization/` | **Pass** | Race produced exactly one `200` and one `409 stale_generation`; pointer ended at v2/generation 2. Self-approval `409`; non-listed approver `403 not_an_approver`. |
| 7 | Invoke the active binding; brief 04 | Invoke by name; request an inactive pin; request an unknown version | `var/verify08/s07-invocation/normalized-response-and-pin/` | **Pass** | Success carries request ID, resolved version and generation. Inactive pin is `409 inactive_version_pin` with version/generation; `docs/api.md` marks `request_id` optional on errors, so its absence is recorded, not failed. |
| 8 | Show audit logs and metrics; brief 05 | Join completed, `policy_denied`, `invalid_input` and `backend_unavailable` calls by request ID; read `/metrics`; scan the registry file for bearer tokens | `var/verify08/s08-audit-metrics/three-outcomes/` | **Pass** | Outcomes stay distinct (`200` completed, `200` unfavorable verdict, `403` policy denial, `422` invalid input, `503` backend unavailable). Metrics expose outcome counts, verdict count, latency histogram and drift counter. No token bytes in the registry. 504 is not exercised (R-08.7). |
| 9 | Detect backend drift; brief 05 | On demand: change the fixture result without changing the schema, evaluate the active version, inspect the drift finding. Periodically: dedicated gateway with `TOOLOPS_PROBE_INTERVAL=2` | `var/verify08/s09-drift/on-demand-golden-regression/`, `var/verify08/s09-drift/periodic-sampler/` | **Pass** | Both paths record `golden_regression`/`periodic_golden_regression` at generation 2/1 with the expected literal and an observed hash. Periodic finding has no evidence row (`evidence_id: null`). |
| 10 | Roll back to a prior approved version; brief 06 | Roll back to v1 with expected generation 2 and a reason; invoke; attempt a rollback to v2 whose live probe must fail | `var/verify08/s10-rollback/pointer-history-and-failed-probe/` | **Pass** | Pointer moved to v1/generation 3 and the next call resolved v1/g3. Failed target probe returned `409 probe_failed` and left the route intact. Transition history: v1→v2→v1. |
| 11 | Reproduce the lifecycle from a clean checkout; brief 07 | Clone the resolved snapshot (current HEAD by default, `--snapshot`/`TOOLOPS_VERIFY_SNAPSHOT` for a historical ref) into `var/verify08/clean/`, run `scripts/install.sh` and `scripts/demo.sh` on a fresh database | `var/verify08/s11-clean-clone/clone-demo/` | **Pass** | Demo exited 0 and covered register → evaluate → approve → promote → invoke → drift → rollback → Time conversion (09:00 UTC → 18:00 Asia/Tokyo) → CLI verdict → policy denial. State: 4 approvals, 5 transitions, 6 attempts, 1 drift finding, 11 evidence rows. Real Everything/Time still unqualified (D-PM-05). |

## Counts

- Scenarios 1–11: **10 pass, 1 not exercised, 0 fail.**
- Executable checks: **62 pytest tests, 0 failures, 0 errors, 0 skipped** (51 unit + 9 lifecycle + 1 sampler + 1 clone).
- Application defects found: none in the final run.

## Limitations and observations

- **D-PM-04:** Docker Compose is authored but unbuilt and unrunnable here; scenario 1 stays not exercised.
- **D-PM-05:** Everything and Time were never started. Scenarios 2, 9 and 11 use the local stdio fixtures; no live-server coverage is implied.
- **Not exercised:** HTTP `504 deadline_exceeded` (no delay knob in the fixture; R-08.7), `429 quota_exceeded` (not an acceptance scenario), and deprecation/revocation (no route by R-06.1).
- **Observed, not failed:** the `409 inactive_version_pin` envelope omits `request_id`; `docs/api.md` marks error `request_id` optional. Schema violations surface as the `invalid_input` outcome class rather than a separately named validation counter.
- Evidence redaction: no tokens, secrets, manifest text or raw invocation inputs are stored; inputs and manifests appear only as digests.
