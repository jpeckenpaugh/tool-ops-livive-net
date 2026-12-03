# Stage 08 · Verification

**Delivered** on 2026-12-02 against `08cf2a1311e3dc213db54fd93d74d05219c90556` (resolved from HEAD at run time). No commit has been made by this stage.

## Outputs

- `docs/verification-report.md` — eleven scenario rows with method, evidence path, result and notes.
- `tests/acceptance/` — `conftest.py`, `support.py`, `test_scenarios.py`, `test_periodic_sampler.py`, `test_scenario_11.py`.
- `scripts/verify.sh` — one command from a cold start; ports 8095/8096/8097, throwaway databases, starts and stops only its own gateways, exits nonzero on failure.
- `var/verify08/` — evidence (gitignored): per-check request/response/audit/metrics/node/result files, JUnit XML, `summary.json`, and the clean clone.

## Checklist provenance

Derived from concept §10, the seven feature briefs, `docs/architecture.md` error mapping/audit fields/walkthroughs, and the PM log. R-08.1 makes scenario 1 not exercised; R-08.2 permits the qualified stdio fixture for scenarios 2 and 11; R-08.3 requires a real clone; R-08.4 supplies a verification token map; R-08.5 requires the concurrent promotion race; R-08.6 requires both drift paths; R-08.7–08.11 fix the evidence form and script behavior. Where the architecture trace conflicts with D-PM-04/D-PM-05, the report cites the rulings.

## Method

`scripts/verify.sh` ran four phases: (1) `tests/unit` for the zero-spawn counter and existing safety tests; (2) scenarios 2–8 and 10 against a gateway on port 8095 with `TOOLOPS_PROBE_INTERVAL=0`; (3) scenario 9's periodic sampler against a second gateway on 8096 with `TOOLOPS_PROBE_INTERVAL=2`; (4) scenario 11 from a `git clone` of the resolved snapshot (HEAD by default; `--snapshot`/`TOOLOPS_VERIFY_SNAPSHOT` for a historical ref) in `var/verify08/clean/`, installing and running the committed demo on a fresh database. Each phase used its own database under `var/verify08/`. Scenario 1's blocker is captured from `docker info`.

Tokens came from `var/tokens-verify.json` (five principals: alice owner, bob approver, carol consumer, erin owner+approver, dave approver). The file was removed on exit; `configs/` was untouched. Evidence requests record inputs and manifests as digests, never tokens or raw payloads.

## Results

- Scenarios: **10 pass, 1 not exercised, 0 fail**.
- Executable checks: **62 tests, 0 failures, 0 errors, 0 skipped** (51 unit, 9 lifecycle, 1 sampler, 1 clone).
- No application defects found in the final run. Three acceptance assertions failed during authoring and were corrected as test bugs, not application changes: a manifest rename also matched `tool_name`; an inactive-pin request-ID assertion exceeded `docs/api.md`; an attempt lookup read the wrong envelope key. No file under `src/`, `configs/` or `docs/architecture.md` was modified.

## Failures and not-exercised rows

- **Scenario 1 — not exercised.** Docker daemon unavailable (D-PM-04); `var/verify08/s01-compose/blocker.txt`. Local `uv` start is evidenced by scenario 11.
- No failed scenario rows.

## Limitations

- **D-PM-04:** Compose is not built or run; parity is unverified.
- **D-PM-05:** Real Everything and Time releases are unqualified; scenarios 2, 9 and 11 use the stdio fixtures only.
- **Not exercised:** HTTP 504, 429 rate exhaustion, deprecation/revocation (no route).
- **Observed, not failed:** `409 inactive_version_pin` omits `request_id` (optional per `docs/api.md`); validation failures surface as the `invalid_input` outcome class.

## Cleanup

Final run exited 0. Ports 8095, 8096 and 8097 were free afterwards; no `toolops` or `uvicorn` process remained; `var/tokens-verify.json` was removed. Temp databases live only inside the gitignored evidence directory. `summaries/pm-log.md` was modified before this stage by the PM's rulings, not by this stage.

## Handoff to stage 09

Report counts and limitations are ready for the README close-out. The verified surface is local `uv` + uvicorn on the stdio MCP fixtures; Compose and live MCP servers remain named gaps, not covered behavior.

## Audit fixes

- 2026-12-02 — Removed the hardcoded `cf0b05c` snapshot pin from `scripts/verify.sh` and the scenario 11 test; the harness now resolves HEAD by default (optional `--snapshot`/`TOOLOPS_VERIFY_SNAPSHOT` for a historical ref), checks out that ref in the clone, records it in `summary.json` and `snapshot.txt`, and passed 62/62 at `08cf2a1311e3dc213db54fd93d74d05219c90556`.

- 2026-12-02 — PM acceptance re-ran the full harness at `924493888d58858a0dfc9be3584c709e014fd18c`: exit 0, 62 checks, scenario 1 still not exercised. The report records that snapshot as the final verified one.
