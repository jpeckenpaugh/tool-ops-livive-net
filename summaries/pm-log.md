# PM log · autopilot run 001

**Date:** 2026-12-02
**Mode:** autopilot, linear (non-forked), target stages 06–09
**Executor:** PM agent
**Revert:** restore the commit preceding this run in a clean sandbox; no push, no tag.

## Run plan

| Stage | Owner | Gate to advance |
|---|---|---|
| 06 · Implementation | sub-agent | interrogation → PM ruling → execute → PM audits outputs and commits |
| 07 · Admin client | sub-agent | same |
| 08 · Verification | sub-agent | same; report must be evidence-backed |
| 09 · Documentation | sub-agent | same; README records delivered state |

Interrogation contract: each sub-agent gets one turn to read its instruction file, probe context and files, and return open questions. It does not write. PM answers every question in this log and only then resumes the same agent to execute.

## Decisions

**D-PM-01 · Architecture approval.** The instruction "make it to stage 9 if possible" plus the autopilot grant constitutes approval of snapshot `07d2442b…`. Recorded in `summaries/05-architecture.md` as PM-attested, not as a human signature. Revertable.

**D-PM-02 · No forks.** Single queue, sequential stages. The multi-arm experiment is dropped; token throughput is not the binding constraint, PM attention is.

**D-PM-03 · Stage 06–09 authored locally.** Tool Ops `instructions/build/` stopped at 05. Stages 06–09 are adapted from the pinned upstream workflow at `references/open-code-workflows/instructions/build/`, narrowed to Tool Ops: no browser UI, so stage 07 is the admin CLI client rather than HTML/CSS/JS.

**D-PM-04 · Docker is not a gate.** The Docker daemon is unavailable on this host. Engineering authors `docker-compose.yml` and `Dockerfile` as packaging, but the system must run and be verified locally via `uv` (CPython 3.12.15 is present) and `uvicorn`. Compose parity is recorded as a known gap, not a failure.

**D-PM-05 · Real MCP servers are not a gate.** Qualification of the pinned Everything and Time releases is deferred, per D4. Implementation must ship a local stdio MCP fixture (`echo`, `convert_time`) so the acceptance suite runs offline. A live `npx` probe may be recorded as evidence if it succeeds; it does not gate.

**D-PM-06 · PM commits, agents do not.** Agents write files and summaries; PM audits and commits. This replaces the upstream per-stage commit-and-push convention because pushes are not authorized and a single writer keeps the history atomic.

**D-PM-07 · Repo hygiene.** `.DS_Store` ignored. `todo/pm_notes_001.md` committed as this run's seed input.

## Rulings log

Appended per stage as interrogations return.

### Stage 06

Interrogation returned 8 blocking questions, 8 non-blocking defaults, and 3 ambiguity risks. All resolved. Status: **may proceed**.

**R-06.1 · Admin HTTP surface — approved, with a fixed route table.** The architecture names commands but no paths, so the path table is a declared deviation recorded in a new `docs/api.md`. Exact table:

| Method | Path | Role |
|---|---|---|
| `GET` | `/healthz` | none |
| `GET` | `/metrics` | none |
| `POST` | `/discover` | owner |
| `POST` | `/tools/{name}/versions` | owner |
| `GET` | `/tools/{name}` | consumer |
| `GET` | `/tools/{name}/versions/{version}` | owner |
| `POST` | `/tools/{name}/versions/{version}/evaluate` | owner |
| `POST` | `/tools/{name}/versions/{version}/reject` | approver |
| `POST` | `/tools/{name}/versions/{version}/approve` | approver |
| `POST` | `/tools/{name}/promote` | approver |
| `POST` | `/tools/{name}/rollback` | approver |
| `POST` | `/tools/{name}/invoke` | consumer |

No `POST /admin/{command}` catch-all. The CLI in stage 07 consumes exactly this table.

**R-06.2 · MCP transport — both, stdio gated.** One adapter, transport selected by alias. stdio is the acceptance path per D-PM-05; HTTP aliases are configured and marked unqualified.

**R-06.3 · Tokens — JSON map, three roles, no self-approval.** `configs/tokens.example.json` maps token → `{principal, roles[], scopes[]}`, roles `owner|approver|consumer`. A principal cannot approve its own registration. Example file only; real file mounted at runtime.

**R-06.4 · Unknown version — 404 `unknown_version`.** Distinct from unknown tool (404 `unknown_tool`) and inactive pin (409).

**R-06.5 · Generations — required, expected-current.** `promote`, `rollback`, and `disable` require `expected_generation`; mismatch is 409 `stale_generation` with the route untouched. First activation is generation 0→1. Walkthrough 1's "targeting v1 with generation 2" means *expected current generation*, not the target's.

**R-06.6 · CLI fixture — approved.** Author `tests/fixtures/bin/verdict.py` and a profile under `configs/profiles/`. `scripts/install.sh` marks it executable. This settles the "CLI fixture selection remains open" item for this run.

**R-06.7 · Projection grammar — dotted paths with `[]` index.** Closed grammar; malformed projection fails manifest validation.

**R-06.8 · Audit hash — HMAC-SHA256.** Key from a file named by `TOOLOPS_AUDIT_KEY`; `configs/` holds an example only.

**R-06.9–06.16 · Non-blocking defaults accepted as proposed**, with two annotations:
- *Runner (R-06.15):* in-process worker for this run with `killpg`; the Compose file still declares a separate runner service. Record as a deviation.
- *Sandbox depth (R-06.16):* rlimits + process group + minimal env; memory bounding recorded as unverified on macOS. Do not claim cgroup isolation.

**Ambiguity rulings**
- **A1 · 403 and version fields.** Resolution happens before policy checks. A 401/403 that prevents resolution omits `version`/`generation`; a policy denial after resolution (walkthrough 3) includes both. This reconciles the architecture's sentence with the walkthrough.
- **A2 · Verdict vs. output.** Persist a closed `verdict` field derived from the output; never persist the normalized output itself. The caller receives the output, the audit keeps the verdict.
- **A3 · Promotion evidence.** Promotion does not re-run the full suite. It requires a passing `evaluation` row bound to the exact manifest digest, then appends a separate `promotion_probe` evidence row for the compatibility gate and required goldens. Two evidence kinds, two rows.

**Status: accepted.** I independently re-ran `uv run pytest` (14 passed) and the full demo end to end: register → evaluate → approve → promote g1 → invoke `blue` → v2/g2 → drift on `fixture-b` → `409 stale_generation` → rollback g3 → invoke → convert-time 09:00 UTC → 18:00 Asia/Tokyo → CLI verdict 200 → policy denial 403 with version and generation.

One audit defect found and returned to the owning stage: `scripts/demo.sh` required a pre-running gateway while the README presented it as standalone. Fixed by stage 06 (self-start with a bounded readiness wait, trap-based teardown, reuses and leaves a pre-existing gateway alone). Re-verified by me: exit 0 from a cold start, no process or port left behind.

Deviations accepted as recorded in `summaries/06-implementation.md`, in particular: the declared route table (R-06.1), in-process runner (R-06.15), digest scope excluding live endpoint command/URL, and MCP protocol pin `2025-11-25` negotiated by `mcp==2.3.0`. The digest-scope reading is the one with design weight — it means an endpoint alias edit does not reopen an approval, and behavioral detection rests on probes. I am keeping that, because otherwise routine endpoint rotation would force re-approval of an unchanged contract.

### Stage 07

Interrogation returned 4 blocking questions, 10 defaults, and 4 doc/route mismatches. All resolved. Status: **may proceed** after the stage 06 correction below.

**R-07.1 · No OpenAPI document — accepted.** The gateway intentionally disables `/openapi.json` and `/docs`; `docs/api.md` plus `src/toolops/api/schemas.py` are the contract. Stage 07 derives payloads from those, not from a live schema. Recorded deviation from the stage input.

**R-07.2 · `serve` is the one HTTP-only exception.** `toolops serve` lazily imports the app and launches uvicorn. It is documented as process launch, not data access. Contract 1 ("never imports the registry") still holds for every other command. Keep `toolops-serve` as the entry point `scripts/run.sh` uses.

**R-07.3 · `inspect` chains two routes.** `inspect NAME` reads the consumer route, then, if `active` is non-null, reads the owner route for that version to surface evidence and drift. `inspect NAME --version V` goes straight to the owner route. There is no version-list route; the CLI must say so rather than invent one.

**R-07.4 · Exit codes are a stable map.** 0 ok, 1 transport, 2 usage, 3 401, 4 403, 5 404, 6 409, 7 422, 8 429, 9 502/503/504, 10 500. Map by HTTP status, never by parsing the error code string.

**R-07.5–07.14 · Defaults accepted as proposed**, including single `TOOLOPS_TOKEN`/`--token-file`, no transport retries, `--json` printing the server body verbatim, and base URL from `TOOLOPS_URL`.

**R-07.15 · Status-code correction, split ruling.** `not_an_approver` is an authorization failure and must be **403**, per the architecture. `self_approval` is a conflict-of-interest rule applied to an already-authorized actor and stays **409**. Stage 06 is returned a bounded fix for the first; `docs/api.md` is corrected for both. This is a genuine contract bug, not a documentation preference — the verification stage would have caught it as a mismatch.

**R-07.16–07.18 · Recorded, not fixed.** Missing response bodies in `docs/api.md` are filled in from `schemas.py`; `unknown_suite` and `evidence_mismatch` have no exercised runtime path; no list/disable/drift-acknowledgement routes exist and are out of scope.

**Status: accepted.** Stage 06's 403/409 correction verified (16 tests passed) and committed as `f37aae9`. Stage 07 delivered 35 new CLI tests; I independently re-ran the suite (51 passed) and drove discover → register → eval → approve → promote → stale-promote (exit 6) → inspect through the real gateway on a separate database.

Two post-delivery rulings:

- **`eval` on a failed evaluation exits 0 — confirmed, not a defect.** The HTTP call succeeded; the failing verdict is data, and the architecture already separates a completed call from an unfavorable domain verdict (walkthrough 3). A future promotion pipeline should gate on `status` in the body or a dedicated flag, not on the process code. Recorded in the stage summary and README rather than adding surface now.
- **`inspect` needs a token holding both `consumer` and `owner`.** Documented. The alternative — a new owner-only aggregate route — is real API surface for a presentation concern, so I am not taking it in this run.

### Stage 08

Interrogation returned 6 blocking questions, 5 defaults, and 3 contract conflicts. All resolved. Status: **may proceed**.

**R-08.1 · Scenario 1 is recorded as not exercised.** Compose cannot run on this host (D-PM-04). Row 1 states "not exercised", names the daemon as the blocker, and points at the local `uv` start as supporting evidence under scenario 11. A blocked check reported honestly is a pass for the verification role; a fabricated Compose pass is a failure.

**R-08.2 · Scenarios 2 and 11 pass on the qualified stdio fixture.** The live Everything and Time releases remain named as unqualified gaps in the same row (D-PM-05). The report must not imply live-server coverage.

**R-08.3 · Scenario 11 uses a real clone of `cf0b05c`.** Clone HEAD into `var/verify08/clean/`, run `scripts/install.sh` and the demo against a fresh database. If network fails during `uv sync`, record the blocker; do not substitute a copied tree silently.

**R-08.4 · Verification may generate its own token map.** `var/tokens-verify.json` via `TOOLOPS_TOKENS` is authorized so the self-approval and approver-list refusals can be exercised. `configs/` stays untouched.

**R-08.5 · Scenario 6 requires the real race.** Two concurrent promotes carrying the same `expected_generation`; assert exactly one 200 and one `409 stale_generation`. The sequential case alone does not satisfy the scenario.

**R-08.6 · Drift is evidenced twice.** The on-demand active-version evaluation is primary evidence for scenario 9; a dedicated gateway with `TOOLOPS_PROBE_INTERVAL=2` exercises the periodic sampler as secondary evidence.

**R-08.7–08.11 · Defaults accepted.** 504 is not required for row 8 (fixture has no delay knob) and is listed as uncovered. Evidence lives under `var/verify08/` (gitignored) and the report links it. `scripts/verify.sh` uses a non-default port and temp DB, starts and stops only its own gateway, and exits nonzero on any failed check. Scenario 5 is one row asserting both the failing evaluation and the unsafe CLI start with the zero-spawn counter. Acceptance reads the body `status`, not the process exit code.

**Precedence ruling.** Where the architecture's acceptance trace or a feature brief conflicts with D-PM-04 or D-PM-05, the PM rulings govern and the report cites them as the authority. The trace is a design artifact; this run's scope is set by the rulings.

**Evidence form — approved.** One directory per check under `var/verify08/<scenario>/` containing `request.json`, `response.json`, the matching `audit.json` row, a `metrics.txt` excerpt, and the pytest node ID; plus JUnit XML per suite and a JSONL run log. The report records the verified snapshot as commit `cf0b05c`.

### Stage 09

Interrogation returned 6 blocking questions, 6 defaults, and a stale-statement audit of the README. All resolved. Status: **may proceed**.

**R-09.1 · Status label: "Partially verified."** Ten of eleven scenarios pass, one is not exercised, and the live MCP servers are unqualified. That is not "verified", and it is past "draft".

**R-09.2 · Snapshot citation.** The verified code snapshot is `cf0b05c`. The README cites that hash for the verification result and does not claim the documentation commit for itself. I commit stage 09; the stage does not.

**R-09.3 · README may be rewritten.** Replace the stage-sequential "Current state" narrative with delivered state. Retitle the planned-MCP section as a deferred gap. Keep the concept and design-specification links, since the design record is part of the deliverable.

**R-09.4 · Smoke path is `scripts/demo.sh`.** Clone → `scripts/install.sh` → `scripts/demo.sh` is the documented smoke check. `uv run pytest` is the unit suite (51); `scripts/verify.sh` is the full 62-check acceptance run.

**R-09.5 · Prerequisites get a line.** macOS or Linux, `uv`, CPython 3.12 via `.python-version`, network for the first `uv sync`.

**R-09.6 · Compose lives in known issues.** The quickstart stays on `uv`/`uvicorn`; Compose is named as authored-but-never-built.

**R-09.7–09.12 · Defaults accepted.** State where the token comes from, that commands run from the repo root, and that `inspect` needs consumer+owner. List 504, 429, and deprecation/revocation under known issues with detail deferred to the report. Keep the command list and exit-code map in the README; payloads link to `docs/api.md`. Link the architecture and the verification report; leave the summaries to the repository guide.

**Stale statements confirmed.** The README currently says the project is "proposed", references "six decisions awaiting review", and presents the MCP servers as planned work. All three are false as of this run. The stage must remove or correct each one rather than layering new text over them.

**Status: accepted.** README rewritten to delivered state, stale claims removed, status recorded as "Partially verified" with counts that point at the report rather than a hardcoded hash. Stage 09 also caught two real defects rather than papering over them: a single-token quickstart that could not work under the self-approval rule, and the stage 08 harness pinning `cf0b05c` so it could never pass from a clean checkout. Both were returned to their owning stages and fixed (`d442d03`), then re-verified (62 checks, exit 0).

---

# Run close-out

**Delivered, in commit order**

| Commit | Content |
|---|---|
| `a327c80` | Tool Ops stage 06–09 contracts, PM log, architecture approval record |
| `2cca9cf` | Stage 06 rulings |
| `4ca5467` | Gateway, registry, MCP and CLI adapters, runner, audit, migrations |
| `f37aae9` | `not_an_approver` corrected to 403 |
| `cf0b05c` | `toolops` admin CLI |
| `08cf2a1` | Verification report, acceptance suite, `verify.sh` |
| `d442d03` | Verification harness resolves its snapshot at run time |
| `9244938` | README: delivered state, status, known issues, next actions |

**Numbers.** 10 of 11 concept scenarios pass, 1 not exercised, 0 fail. 62 acceptance checks and 51 unit tests pass. One real contract bug (`not_an_approver` as 409) and two packaging defects (non-self-contained demo, snapshot-pinned harness) were found and fixed rather than documented around.

**Where the work landed**

- The linear, single-queue path was the right call. Three of the four stages each found a defect in the stage before them, which is exactly what sequential ownership is for; forked arms would have produced three copies of the same defect.
- Interrogation mode earned its keep. Every stage returned questions that changed an outcome: the route table, the 403/409 split, the concurrency race, and the harness pin.
- The CDE framing held up as a working lens. "What does this artifact refuse to do, and where is the residual?" is what produced the 403/409 split, the `not exercised` row for scenario 1, and the refusal to claim Compose parity.

**Residual (epsilon), carried, not hidden**

1. Compose is authored but never built. Scenario 1 stays not exercised.
2. Everything and Time are configured but unqualified. All MCP evidence is from the stdio fixture.
3. `504`, `429`, deprecation/revocation, secret-reference resolution, retry execution, and a separate runner service are not implemented.
4. The CLI safety claim is bounded by the argv/profile model; memory bounding is unverified on macOS.

**What I would do next**

1. Qualify the two live MCP servers and re-run scenarios 2, 9 and 11 against them. That is the largest gap between the design and the delivery.
2. Build the Compose stack on a host with a working daemon and close scenario 1.
3. Only then decide whether the unimplemented controls (retry, secrets, deprecation) belong in this MVP or a later pass.

**Revert.** The run is eight local commits on `main`, unpushed. Any of them can be restored into a clean sandbox; `a327c80` is the pre-implementation boundary.

---

# Run 002 · container qualification

**Date:** 2026-12-03
**Trigger:** Docker (OrbStack) is now available.
**Scope:** stages 10 (qualification) and a stage 09 revision (status refresh).

### Stage 10

**R-10.1 · Time bridge is `mcp-proxy`.** `mcp-server-time` is stdio-only; `mcp-proxy==0.15.2` exposes it as Streamable HTTP and keeps the stack to two base images. `supergateway` would add a runtime for no benefit.

**R-10.2 · Live servers are in the default stack.** Scenario 1 waits on both live discovery probes, as the concept requires. The consequence — build-time network dependency on npm and PyPI — is recorded in the report, not hidden behind a profile.

**R-10.3 · Scope.** Build real images, add the two live services, close scenario 1, re-evidence scenarios 2 and 11 against live servers, update the report and status. The runner stays in-process. No new routes or features.

**R-10.4 · Correction to my own plan: scenario 9 stays on the fixture.** I said "re-run 2, 9 and 11 live." That is not honest for 9. Drift detection needs a controllable backend that can return a schema-valid wrong answer; neither upstream server offers a mutation knob. Scenario 9 keeps the `fixture-b` instrument, and the report says so. Live coverage applies to 1, 2 and 11.

**R-10.5 · Pins.** `@modelcontextprotocol/server-everything@2.4.0` (native `streamableHttp`), `mcp-server-time==2026.11.27`, `mcp-proxy==0.15.2`. Image digests recorded. No floating tags.

**R-10.6 · No adapter rewrite.** If the HTTP transport path needs a fix to work against a real server, that is a finding to report before changing the adapter. The adapter was written against the protocol, not against a live peer, so a defect is plausible — but it must be diagnosed, not papered over.

**R-10.7 · Secrets stay mounted.** No token or audit key in an image layer or Compose literal.

**R-10.8 · Definition of done.** Cold `compose-up.sh` to healthy, both discovery probes pass, live echo promoted and invoked, live convert_time returns 18:00, teardown leaves nothing behind. Anything less is a partial qualification and must be reported as such.

**R-10.9 · Binding and endpoints.** Gateway runs with `TOOLOPS_HOST=0.0.0.0` inside the container while Compose publishes `127.0.0.1:8080` on the host. `configs/endpoints.compose.json` is mounted read-only and selected by `TOOLOPS_ENDPOINTS`; the host `configs/endpoints.json` is untouched.

**R-10.10 · `.dockerignore` is mandatory.** Exclude `.venv`, `var`, `configs/tokens.json`, the rendered profile and manifest, `references`, `*.pdf`, `.git`, and `.pytest_cache`. The current `COPY configs ./configs` would bake a live token file into a layer. Prove it with `docker history`, not by assertion.

**R-10.11 · Cold-clone secrets.** `compose-up.sh` generates the token file and audit key before `up`, reusing `scripts/install.sh` logic. Compose uses long-form secrets with `uid: "10001"` and `mode: "0440"` so the unprivileged gateway can read them.

**R-10.12 · Adapter fixes are pre-authorized within a narrow class.** R-10.6 stands for redesigns, but qualification exists to find peer mismatches. You may make surgical fixes only if a live pinned peer blocks integration, limited to: widening the accepted handshake version set to include what that peer negotiates, and the two concrete defects you found (the dead `types.McpError` branch and the unchecked `types.Result` path). Each fix requires a recorded defect entry and a regression test. Anything beyond that stops and reports.

**R-10.13 · Manifests come from live discovery.** Regenerate the echo and convert-time manifests from what each server actually advertises, bound to `everything-http` and `time-http`. The fixture manifests stay as they are for scenario 9.

**R-10.14 · Pin at build, not at runtime.** `mcp-server-time` and `mcp-proxy` install during image build; no `uvx`-style runtime fetch. Everything runs `streamableHttp` with flags pinned in the Dockerfile. Confirm port and path by hand before wiring Compose.

**R-10.15 · Readiness proves MCP, not TCP.** Each MCP service healthcheck performs a JSON-RPC `initialize` with `Accept: application/json, text/event-stream` and requires a result. Node for the Everything image, the venv's Python for Time. No `curl` in either slim base.

**R-10.16 · Small defaults accepted.** Base image digests pinned (including a `@sha256` for `python:3.12-slim`); `uv run --frozen`; verify `ZoneInfo("Asia/Tokyo")` in-image and add `tzdata` only if missing; named volume only, and verify SQLite survives a restart.

**Status: accepted.** I independently ran `scripts/compose-verify.sh` from cold: build, healthy gateway, both live `initialize` handshakes, discovery, live echo and convert_time, `down`/`up` persistence, and teardown with no leftovers. I also re-ran `pytest` (53) and `scripts/verify.sh` (64 checks, exit 0).

Two adapter defects were fixed under R-10.12 and are correctly recorded as defects, not as polish: a dead `types.McpError` branch that mislabelled protocol errors as `backend_unavailable`, and an unchecked non-`CallToolResult` path. Both have regression tests. A third fix was Time-specific: `mcp-proxy` returned `421` until `--allowed-host` matched the Compose host header.

One audit correction: the report's evidence rows were updated but its Counts section still said "10 pass, 1 not exercised". Returned and fixed; `scripts/verify.sh`'s closing line no longer claims scenario 1 is unexercised, since Compose now covers it.

**Carried risk (new).** Everything 2.4.0 declares `engines.node >= 24` and runs on the mandated `node:20` base. Every exercised tool passes, so this is recorded as a risk rather than treated as a failure. If upstream starts using a Node 24-only API, this breaks silently at build time. It belongs in the README, not just the report.

### Stage 09 revision (run 002)

**R-09.13 · Status moves to "Verified" for the eleven scenarios.** They now all pass: 1 through Compose, 2 and 11 against live servers, 9 on the controllable fixture. "Partially verified" would be false. The known-gaps list stays long and explicit; "verified" describes scenario coverage, not production readiness.

**R-09.14 · Compose is promoted from known issue to supported path.** The README gains a Compose section (`scripts/compose-up.sh`, `scripts/compose-verify.sh`) beside the `uv` development path. The old "authored but never built" text must go, not be softened.

**R-09.15 · New known issues.** Add the Everything `node>=24` risk and the build-time network dependency (npm, PyPI, base images). Remove the two resolved entries (Compose unverified, live MCP unqualified). Counts become 53 unit and 64 acceptance checks.

**R-09.16 · Do not overclaim.** "Verified" must never read as "production ready". The unimplemented controls — retry execution, secret-reference resolution, deprecation/revocation, a separate runner service — remain listed, as does unverified memory bounding and unexercised `504`/`429`.

## Residual (epsilon)

Unresolved items I am carrying to the end of the run rather than resolving inline:

- Compose parity unverified (D-PM-04).
- Real Everything/Time release pairing unqualified (D-PM-05).
- Scope of the CLI safety claim remains limited to the sandboxed profile model, as the architecture states.

These are expected residuals, not failures. What would be a failure is leaving them unrecorded.

---

# Run 002 close-out

**Delivered**

| Commit | Content |
|---|---|
| `3c09a41` | Stage 10 contract and run-002 rulings |
| `9eef2e0` | Compose stack with live Everything and Time; two MCP adapter defects fixed |
| this commit | README status refresh for the qualified stack |

**Verified by me, not only by the stage**

- `scripts/compose-verify.sh` from cold: build → healthy gateway → both live `initialize` handshakes → discovery → live echo and convert_time → `down`/`up` persistence → teardown with no containers, networks or volumes left.
- `uv run pytest` → 53 passed.
- `scripts/verify.sh` → 64 checks, exit 0.
- Image sizes after build: gateway 435 MB, Everything 372 MB, Time 502 MB. Not minimal, but within the "minimal base images" constraint and dominated by the Python/Node runtimes and the two Time virtualenvs.

**What qualification actually bought**

Three defects that no fixture could have exposed:

1. The MCP adapter's negotiation mapper referenced `types.McpError`, which does not exist in `mcp` 2.3.0. Protocol errors were being reported as `backend_unavailable`. Dead code that silently degraded diagnosis.
2. `tools/call` read `is_error` without checking the result type. A meta-only `types.Result` would have raised `AttributeError` outside the try block.
3. `mcp-proxy` rejected the Compose host header with `421` until `--allowed-host` was pinned.

Both adapter defects now carry regression tests. This is the clearest argument for the chapter's build-time/runtime split: the deterministic parts were fine; the failures lived at the seam between our assumptions and a real peer.

**Residual**

1. Everything 2.4.0 declares `engines.node >= 24` and runs on `node:20`. Exercised tools pass; the risk is recorded, not resolved.
2. Build-time network is now a hard dependency of scenario 1.
3. Retry execution, secret-reference resolution, deprecation/revocation and a separate runner service remain unimplemented.
4. `504` and `429` remain unexercised.
5. Memory bounding is unverified on macOS.

**Status.** Eleven of eleven concept scenarios now pass with recorded evidence. "Verified" means scenario coverage; the five residuals above are what stands between this and production readiness.

**Revert.** Run 002 spans `3c09a41` to this commit, unpushed. Run 001's boundary at `a327c80` still restores the pre-implementation state.

---

# Run 003 · demo console

**Date:** 2026-12-03
**Trigger:** request for a minimal browser surface showing status, endpoints and one or two scenarios.
**Scope:** stage 11, plus a README section.

### Stage 11 rulings

**R-11.1 · Gated, off by default.** `TOOLOPS_DEMO_UI=1` registers the routes; otherwise 404. `scripts/run.sh` and `compose-up.sh` set it on because they are development entry points. Any other deployment is unaffected.

**R-11.2 · Server-rendered, one page, no framework.** `GET /ui` returns HTML with inline CSS and no external requests. The page must render usefully with JavaScript disabled; forms POST back. A demo console does not earn a build step.

**R-11.3 · The URL token gates the console, not each API call.** The browser credential is a `demo-console` role, generated per install and printed as `http://127.0.0.1:8080/ui?token=…`. Scenarios run server-side as `demo-owner`, `demo-approver` and `demo-consumer`. This keeps the self-approval control intact — a single all-roles token would trip it on every seed — and keeps real operator tokens out of a URL.

**R-11.4 · Accept the URL-token tradeoff, document it.** A query-string credential lands in shell history and browser history. That is acceptable for a loopback demo credential that can only reach `/ui` and can be regenerated, and it must be stated in the README. If the console ever becomes a product surface, this is the first thing to replace.

**R-11.5 · Fixed scenarios.** Seed/activate, invoke, promote-and-roll-back. No arbitrary tool, endpoint or path from the browser. The echo message is the only free input, capped and schema-validated.

**R-11.6 · Drift is not in the console.** Live servers cannot be perturbed. The page links to `scripts/demo.sh`, which owns the drift walkthrough. Do not simulate drift in the browser.

**R-11.7 · The page may read; only scenarios may write.** Discovery and registry listing are read-only. Mutations occur only inside the fixed scenario handlers, under the fixed demo principals.

**R-11.8 · Idempotent seed.** Re-seeding with an unchanged digest reuses the version and says so. It must not create a second active pointer or silently bump the generation.

**R-11.9 · Startup surfaces the URL.** `install.sh` writes `var/demo-url.txt`; `compose-up.sh` prints the URL after health and discovery succeed. A URL printed before the stack is healthy is a broken promise.

**R-11.10 · No contract creep.** No new JSON endpoints, no new CLI command, no change to `docs/api.md`. The demo module and read-only registry helpers are the whole footprint.

**R-11.11 · Scenarios dispatch through the real app.** Fixed handlers call the gateway over an in-process ASGI transport with internal demo tokens. Auth, policy, rate limit, audit and registry stay single-sourced. Copying route logic into the console is forbidden.

**R-11.12 · Four tokens, not one.** `install.sh` idempotently ensures `demo-console`, `demo-owner`, `demo-approver` and `demo-consumer` entries. The console token carries only the `demo-console` role, which grants nothing on normal routes; the scenario principals carry the normal roles and scopes. This keeps self-approval intact and keeps a leaked console token useless against the API.

**R-11.13 · `demo-console` may be added to `ROLES`.** That is the one approved `auth.py` footprint exception. It must not confer any owner/approver/consumer permission.

**R-11.14 · No new audit subsystem.** Scenario 2 produces an `invocation_attempts` row like any call. Scenarios 1 and 3 produce evidence and transition rows, which the page shows. The contract's "audit row" language means "a persisted record", not a new per-call table. Do not add one.

**R-11.15 · Gating is behavioural.** The router is always registered; the handler returns 404 when `demo_ui` is false. Import-time registration cannot be tested cleanly, and behaviourally-404 is what the contract means.

**R-11.16 · Discovery uses `discover(alias)`,** run concurrently, 2 s per alias and a 5 s overall cap. `inspect` needs a tool binding and is the wrong primitive for an endpoint list. Failures render as `down` with an error code; the page never fails because a backend is down.

**R-11.17 · Seed picks the first qualified alias that advertises `echo`,** synthesizes a fixed manifest owned by `demo-owner` with `demo-approver` as approver, and reuses an existing version when the digest matches. If no qualified alias exists, it says so instead of failing.

**R-11.18 · Scenario 3 prepares its own v2.** The button registers, evaluates, approves and promotes a second version, then rolls back to v1 with a reason. It must render both transitions. If preparation fails, it reports why; it never fabricates a transition.

**R-11.19 · Token in URL, then exchange it.** `GET /ui?token=…` validates, sets an HttpOnly `SameSite=Strict` cookie, and 303-redirects to `/ui` without the token. Send `Referrer-Policy: no-referrer` and `Cache-Control: no-store`, keep the token out of links and form actions, and redact `token=` from `/ui` access-log lines. `?token=` keeps working, which is the requirement; the token just stops living in the address bar.

**R-11.20 · CSRF nonce per render.** Forms POST with the cookie plus a per-render nonce. No hidden token field.

**R-11.21 · Registry read helpers.** Add only `list_tools_with_active`, `find_version_by_digest`, `versions_for`, `all_evidence`, `all_drift`. HTML is stdlib `html.escape` and string composition; no template dependency, no build step.

**Precedence.** These rulings override the stage contract where they differ, in particular R-11.14 (audit), R-11.15 (gating) and R-11.16 (discover).

**Status: accepted.** I re-ran `pytest` (64) and `scripts/verify.sh` (75 checks, exit 0), then exercised the console myself in both environments.

Local (`uv`, fixtures): `/ui` without a session returned 401; the query token exchanged for an HttpOnly `SameSite=Strict` cookie with a 303 and `no-referrer`/`no-store`; the page listed all four aliases with the two HTTP backends marked down and the two stdio fixtures up. Seed produced `demo-1.0.0` at generation 1 with two evidence rows; a second seed reported reuse and left the pointer and generation unchanged; invoke returned request ID `b88e69b5…` with `{"message":"blue"}` at version `demo-1.0.0` generation 1; promote-v2-then-rollback produced g1 → g2 → g3. The console token got `403` on `POST /tools/echo/invoke`.

Compose (live servers): `compose-up.sh` printed the URL only after both discovery probes passed. The page showed `everything-http` and `time-http` healthy with 16 and 3 tools, seed selected the live qualified endpoint, and invoke returned `Echo: blue`. Teardown removed containers, network and volume.

One audit note: the stage left a gateway process running on 8080 after its manual verification. Not a product defect, but the stage contract asks for a clean machine; I killed it, and it is worth restating in future contracts that "leave nothing running" includes verification servers.

**Tradeoff accepted.** The console's query token is a disposable loopback credential with a role that grants nothing on the real API. It is exchanged for a cookie, stripped from the address bar, kept out of links and forms, and redacted from access logs. The residual exposure is shell and browser history, which is the cost of the requested `?token=` starter URL.

**Revert.** Run 003 spans `ceb8a03` to this commit.
