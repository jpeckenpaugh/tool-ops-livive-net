# Stage 06 — Implementation (gateway, registry, adapters)

## Role / Purpose

Implement the Tool Ops control plane per the approved architecture: the FastAPI gateway, the SQLite registry, the evaluation worker, the MCP and CLI adapters, the isolated CLI runner, policy, audit, and metrics. Produce a system that runs locally and that stage 07 and stage 08 can exercise. Do not build the admin client; stage 07 owns it.

## Inputs

- `concept.md`
- `features/briefs/*.md`
- `docs/architecture.md` — decisions D1–D6 are accepted
- `environment-notes.md`
- `summaries/05-architecture.md`
- `summaries/pm-log.md` — PM rulings D-PM-04 and D-PM-05 narrow this stage

## Outputs

- `pyproject.toml` — `requires-python = ">=3.12"`, pinned dependencies, a `toolops` package.
- `src/toolops/` with separated modules: `api/` (FastAPI app and routes), `registry/` (models, migrations, transactions), `adapters/mcp/`, `adapters/cli/`, `runner/`, `evals/`, `policy/`, `audit/`, `monitoring/`.
- `migrations/` or startup DDL — the SQLite schema from the architecture.
- `configs/` — endpoint aliases, executable profiles, token example. No secrets.
- `scripts/install.sh`, `scripts/run.sh`, `scripts/demo.sh`.
- `docker-compose.yml`, `Dockerfile` — packaging only; not required to run.
- `tests/fixtures/mcp_stdio_fixture.py` — a stdio MCP server exposing `echo` and `convert_time`.
- `tests/unit/` — your own unit tests.
- `summaries/06-implementation.md`.

## Contract

1. **Single writer.** Only the registry module writes SQLite. The gateway process is the only writer.
2. **Immutable manifest.** Closed YAML schema, `manifest_version: 1`, canonical-JSON digest, duplicate-key rejection, exactly one binding.
3. **Routing.** One active pointer per tool with a generation. Pointer updates are transactional and recheck the expected generation; a stale generation fails without touching the route.
4. **Invocation.** Resolve the pointer once, hold the resolved version and generation through completion, reserve a durable audit row before dispatch, finalize before reporting success.
5. **Errors.** 401/403 auth and scope, 404 unknown tool, 409 inactive pin or no active binding, 422 invalid input, 429 quota, 502 invalid backend output, 503 unavailable backend, 504 deadline.
6. **CLI safety.** Argv array only, never a shell string. Absolute binary from the profile, allowlisted slots and values, minimal environment, bounded output, process-group kill on timeout. A policy denial must not spawn a process at all.
7. **MCP.** Negotiate, page `tools/list`, invoke `tools/call`, record the discovered schema digest, separate protocol errors from tool execution errors.
8. **No leakage.** Raw inputs, outputs, tokens, and CLI stderr stay out of logs. Audit stores a keyed hash of canonical input.
9. **Runtime.** Python 3.12 via `uv`. No Docker required. `scripts/run.sh` starts uvicorn on `127.0.0.1:8080` (configurable) against a local SQLite file.
10. **Boundaries.** Do not modify `references/`, `docs/architecture.md`, or `concept.md`. Do not commit or push.

## Implementation guidance

Where the architecture states shape without content, resolve minimally and record it in the summary: seed/fixture content, the static token file format, the output projection grammar, and the exact SQLite DDL. Flag anything the admin client or verification stage must know.

## What NOT to do

- Do not implement the admin CLI or any operator commands. Expose the HTTP API only.
- Do not add endpoints the architecture does not define.
- Do not weaken the CLI allowlist to make a test pass.
- Do not treat Compose parity as verified.
- Do not invent a second persistence layer.
- Do not commit.

## Summary and handoff

Write `summaries/06-implementation.md` using the shared template. State what runs, the exact command to start it, every deviation and open question, and the known gaps from D-PM-04 and D-PM-05. Do not commit; report completion to the PM.
