# Stage 11 — Demo console

**Status:** delivered, verified locally. Not committed (R-11.10 / run rules).

## Routes

All demo routes are registered unconditionally and gated at request time on
`TOOLOPS_DEMO_UI` (R-11.15). With the flag unset every route below returns 404.

| Method | Path | Auth |
|---|---|---|
| `GET` | `/ui` | `?token=` or the demo session cookie |
| `POST` | `/ui/scenarios/seed` | cookie + per-render CSRF nonce |
| `POST` | `/ui/scenarios/invoke` | cookie + nonce |
| `POST` | `/ui/scenarios/promote-rollback` | cookie + nonce |

`GET /ui?token=…` validates that the token resolves to the `demo-console` role,
sets an HttpOnly `SameSite=Strict` cookie on path `/ui`, and 303-redirects to
`/ui`. A missing or invalid session returns 401 HTML with no dashboard. Every
demo response carries `Referrer-Policy: no-referrer` and `Cache-Control:
no-store`. The `/ui` handler clears `scope["query_string"]` after reading the
token, so access-log lines record `GET /ui`, never `token=` (R-11.19).

## What the page shows

One server-rendered HTML page with inline CSS and no external requests, script
or template dependency (`html.escape` + string composition). It shows:

- gateway status, database path, and counts of tools, versions, evidence and
  drift;
- every configured endpoint alias with transport, qualified flag, up/down state,
  negotiated protocol, advertised tool names, or the error code for a backend
  that is down. Discovery uses `discover(alias)` concurrently, 2 s per alias and
  a 5 s overall cap (R-11.16);
- every registered tool with active version, generation, status, evidence count
  and drift count;
- the three fixed scenario forms and the results of the current POST;
- a banner that the page mutates this gateway's registry and is not the API, and
  a note pointing drift at `scripts/demo.sh`.

## Scenarios

Scenarios dispatch through the real app over `httpx.ASGITransport` with internal
`demo-owner`, `demo-approver` and `demo-consumer` tokens (R-11.11). No route logic
is copied. The console token cannot call any normal API route.

1. **Seed and activate.** Picks the first qualified alias advertising `echo`,
   synthesizes a manifest owned by `demo-owner` with `demo-approver` as approver,
   then registers, evaluates, approves and promotes. Re-running with an unchanged
   digest reuses the version, reuses the passing evaluation, and reports that it
   is already active with the generation unchanged.
2. **Invoke.** Calls the active tool with the supplied message (capped at 128
   characters, validated by the manifest schema) and renders status, request ID,
   normalized output, resolved version and generation.
3. **Promote v2, then roll back.** Registers/evaluates/approves `demo-2.0.0`,
   promotes it, then rolls back to `demo-1.0.0` with a reason, rendering both
   transitions and generations. Setup failures are reported; transitions are
   never simulated.

## Registry and auth footprint

Read helpers added to `registry/store.py` (R-11.21): `list_tools_with_active`,
`find_version_by_digest`, `versions_for`, `all_evidence`, `all_drift`.
`auth.py` adds `demo-console` to `ROLES` (R-11.13); it grants no owner,
approver or consumer permission. `settings.py` gains `demo_ui`. `app.py`
includes the demo router — required by R-11.15 though not named in the stage
footprint. No JSON API, CLI command or API document changed.

## Tokens and startup

`scripts/install.sh` idempotently ensures the four demo entries in
`configs/tokens.json`, reusing an existing token by principal, then writes
`var/demo-url.txt` and prints the URL. It supports `--tokens-only` so
`scripts/compose-up.sh` can ensure tokens without rebuilding the CLI profile.
`compose-up.sh` ensures tokens, then prints the host-facing URL only after health
and both discovery probes pass. `scripts/run.sh` defaults `TOOLOPS_DEMO_UI=1`;
Compose sets it explicitly.

## Verification

Unit tests: `uv run pytest` → **64 passed** (11 new demo-console tests covering
404 gating, 401, token exchange and headers, page content, down backend, CSRF,
seed idempotence, invoke, promote/rollback and console-token rejection).

`scripts/verify.sh` → **PASS**, four phases, 75 JUnit tests, 0 failures/errors/
skips. Evidence under `var/verify08/`. The clean-clone phase resolves committed
HEAD, so it exercises the pre-stage snapshot until the PM commits.

Manual end-to-end on port 8099 with a fresh database:

- `GET /ui?token=…` → 303, `Location: /ui`, HttpOnly SameSite=strict cookie,
  no-referrer/no-store; following the cookie renders the page listing
  `fixture-a`, `fixture-b`, `everything-http`, `time-http`; the two live HTTP
  aliases render down in this local run.
- Access log recorded `GET /ui` with no `token=` string.
- Seed 1 → 200 with register 201, evaluate 200, approve 200, promote 200;
  pointer `echo`/`demo-1.0.0`/generation 1, one transition.
- Seed 2 → 200 with “reuse version” and “already active; generation unchanged”;
  pointer and transition count unchanged.
- Invoke `blue` → 200, output `{"message": "blue"}`, version `demo-1.0.0`,
  generation 1; `invocation_attempts` records principal `demo-consumer` and
  outcome `completed`.
- Promote/rollback → 200; transitions `demo-1.0.0`/g1 → `demo-2.0.0`/g2 →
  `demo-1.0.0`/g3.
- Console token on `POST /tools/echo/invoke` → 403 `forbidden`.
- `GET /ui` without a session → 401.
- With `TOOLOPS_DEMO_UI=0`, `/ui?token=…` and `/ui/scenarios/seed` → 404.

No process or port started for this stage remained running.

## Incomplete / residual

- The page seeds against the first qualified stdio fixture on the host config
  and against `everything-http` under Compose; the HTTP projection assumes a
  text payload, so a different live echo server would need its own suite and
  projection.
- Scenario 3 prepares its own v2, but re-running it while v2 is active requires a
  seed first; it refuses rather than guessing.
- The query token remains in shell/browser history by design (R-11.4); the
  cookie exchange and log redaction reduce, not remove, that exposure.
- Compose was not started for this stage; `compose-up.sh` changes are reviewed
  but not exercised here.
