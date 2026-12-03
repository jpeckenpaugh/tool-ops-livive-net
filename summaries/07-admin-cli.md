# Stage 07 · Admin client (CLI)

**Delivered** on 2026-12-02 against `docs/api.md` at `f37aae9` and PM rulings R-07.1–R-07.18. No commit has been made.

## Outputs

- `src/toolops/cli/__init__.py`, `client.py`, `main.py` — HTTP transport, exit-code map, argument parsing, renderers and the nine commands.
- `pyproject.toml` — `toolops = "toolops.cli.main:main"`; `toolops-serve` is unchanged for `scripts/run.sh`.
- `tests/unit/test_cli.py` — 35 offline tests.
- `README.md` — operator CLI section added (stage 09 still owns the final close-out).

No file under `src/toolops/api`, `registry`, `adapters`, `references/`, `concept.md` or `docs/architecture.md` was modified.

## Command inventory

| Command | Route(s) consumed | Notes |
|---|---|---|
| `serve` | none (process launch) | Lazy-imports `toolops.api.app:main` per R-07.2; `--host`/`--port` override `TOOLOPS_HOST`/`TOOLOPS_PORT`; must run from the repository root because `Settings.root` is `cwd`. |
| `discover ALIAS` | `POST /discover` | Renders alias, negotiated protocol, server name/version, tool count and per-tool schema digest. |
| `register FILE` | `POST /tools/{name}/versions` | Parses only `name` locally to build the path; sends the file text verbatim as `manifest`. |
| `eval NAME VERSION [--suite]` | `POST .../evaluate` | `[--suite]` omitted sends `{}`; server defaults the suite to the tool name. |
| `reject NAME VERSION --reason` | `POST .../reject` | `--reason` required locally and server-side. |
| `approve NAME VERSION [--evaluation-id] [--reason]` | `POST .../approve` | Omits optional keys so the server selects the latest passing evaluation. |
| `promote NAME VERSION --expected-generation N [--reason]` | `POST /tools/{name}/promote` | Body always carries `version` and `expected_generation`. |
| `rollback NAME VERSION --expected-generation N --reason` | `POST /tools/{name}/rollback` | `--reason` required. |
| `inspect NAME [--version V]` | `GET /tools/{name}` then `GET /tools/{name}/versions/{V}` | R-07.3 chaining; `--version` goes straight to the owner route. |

`--json`, `--url`, `--token-file` and `--timeout` are available on every HTTP command. There is no `invoke` command; invocation is exercised by curl, as the stage requires.

## Exit-code map (R-07.4)

| Exit | Cause |
|---|---|
| 0 | 2xx response (including `status: failed` evaluation bodies and `status: rejected` decisions) |
| 1 | transport failure (`httpx.HTTPError`); no automatic retry |
| 2 | usage error: argparse failure, missing/empty token, unreadable manifest or non-YAML manifest |
| 3 | 401 |
| 4 | 403 |
| 5 | 404 |
| 6 | 409 |
| 7 | 422 |
| 8 | 429 |
| 9 | 502, 503, 504 |
| 10 | 500 and any unlisted status |

Mapping is by HTTP status only; the error `code` string is rendered, never parsed for control flow.

## Verification

All commands ran on this host against a live gateway started by `scripts/run.sh` with `TOOLOPS_DB=var/verify07.db TOOLOPS_PORT=8091`, using the generated `configs/tokens.json` (`tok_owner_example`, `tok_approver_example`, `tok_consumer_example`). The original `var/toolops.db` was not touched.

- `discover -a fixture-a` → exit 0, 2 tools, protocol `2025-11-25`, server `toolops-fixture 0.1.0`.
- `register echo-fixture-a.yaml` → exit 0, `echo 1.0.0 draft`; `inspect echo` before activation → exit 0, `active: none` plus the no-version-list note.
- `eval echo 1.0.0` → exit 0, `passed`, 5 checks (compatibility, golden:blue, two negatives, latency).
- `approve echo 1.0.0` (approver) → exit 0; `promote echo 1.0.0 --expected-generation 0` → exit 0, generation 1.
- `register echo-fixture-b.yaml`, `eval`/`approve`/`promote 2.0.0 --expected-generation 1` → exit 0, generation 2; curl invoke returned version 2.0.0/generation 2.
- Repeating `promote 2.0.0 --expected-generation 1` → exit **6**, `error 409 stale_generation … (generation=2)`, one HTTP call, no retry. `--json` printed the server envelope verbatim and still exited 6.
- `rollback echo 1.0.0 --expected-generation 1` → exit 6; with `--expected-generation 2` and a reason → exit 0, generation 3; curl invoke returned version 1.0.0/generation 3.
- `inspect echo` → exit 0, two chained requests, active 1.0.0/generation 3, 4 evidence rows, 1 approval, drift none. Drift display proved by promoting 2.0.0 at generation 4, writing `var/fixture-b.txt`, evaluating 2.0.0 (`failed`, exit 0, golden mismatch), then `inspect echo`: `drift findings: 1 golden_regression on 2.0.0 (generation 4)` with the finding detail.
- `inspect echo --version 2.0.0` → exit 0, one request, evidence/approvals/drift for that version shown.
- `register var/echo-v3.yaml`, `reject echo 3.0.0 --reason …` → exit 0; `inspect echo --version 3.0.0` shows `rejected by bob` and the reason.
- `inspect ghost-tool` → exit 5 `unknown_tool`; `eval` with a consumer token → exit 4 `forbidden`; bogus token → exit 3 `unauthenticated`; `reject` without `--reason` → exit 2.
- `inspect echo --token-file var/token07.txt` → exit 0 with `TOOLOPS_TOKEN` unset; the token never appeared in any output.
- `toolops serve --port 8092` (separate DB) answered `GET /healthz` with `{"status":"ok"}`, then the listener was killed.
- `uv run pytest` → **51 passed** (35 CLI + 16 existing). Gateway stopped afterwards; ports 8091/8092 free and no `toolops`/`uvicorn` process remained.

## Deviations

1. **No OpenAPI document** (R-07.1). Payloads were derived from `docs/api.md`, `api/schemas.py` and route code.
2. **`serve` is the only process-launch command** (R-07.2). It sets `TOOLOPS_HOST`/`TOOLOPS_PORT` from flags before importing the app. `toolops-serve` remains the entry point `scripts/run.sh` uses.
3. **`--json` on a chained inspect** prints the owner-route body (the second response), not both responses; a consumer-only inspect prints the consumer body. The stage contract's "server body verbatim" is ambiguous for a two-request command; this is the default taken.
4. **Client-side failures have no server body.** With `--json`, a transport failure prints a local `{"error": {"code": "transport_error", "message": …}}` object; usage errors always go to stderr with exit 2.
5. **`register` does minimal local parsing** — only `name`, to build the path. All manifest validation stays server-side.
6. **A failed evaluation exits 0.** The HTTP request succeeded; the verdict is in `status: failed`. Any other choice would violate R-07.4's status-only map. Flagged below for the PM.
7. README was updated because the runnable command surface changed; stage 09 may rewrite it.

## Gateway observations (not fixed)

- No gateway defect found. Every command mapped to R-06.1 routes and the status codes matched `docs/api.md` at `f37aae9`, including `not_an_approver` → 403 and `self_approval` → 409 (R-07.15).
- A stale-generation `promote`/`rollback` still records a probe evidence row before the transaction rechecks the generation. This matches the architecture's "record the failed attempt" requirement, so the CLI displays duplicate `promotion_probe` rows rather than treating them as an error.
- `GET /tools/{name}/versions/{version}` returns `drift` for the whole tool, not just that version. The CLI prints what the route returns.
- `evidence_for` includes the raw `details_json` string alongside parsed `details`; the human renderer ignores it.

## Open items for the PM

1. **Failed-evaluation exit code.** Should `eval` return nonzero when the recorded status is `failed`? Current behavior: 0. Options: keep 0 (status-only mapping) or add a named nonzero (e.g. 11) for a completed-but-failed evaluation. Recommend keep 0 and let `--json`/human output carry the status, because R-07.4 is status-only.
2. **`inspect` role requirement.** The chained owner view needs a token holding both `consumer` and `owner`. An approver-only token gets 403 on the second request (exit 4). Recommend documenting the combined-token requirement rather than changing the route table.
