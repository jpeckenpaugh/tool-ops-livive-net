# Stage 07 — Admin client (CLI)

## Role / Purpose

Build the operator-facing client against the gateway's HTTP API. In Tool Ops the "frontend" is a CLI, not a browser surface: the concept explicitly excludes a rich UI, and the architecture defines the operator commands. This stage makes the lifecycle reachable by a human.

## Inputs

- `features/briefs/*.md`
- `docs/architecture.md` — interfaces, error mapping, state transitions
- `summaries/06-implementation.md` — what exists and how to start it
- The running gateway's OpenAPI document (`/openapi.json`), not a guess
- `summaries/pm-log.md`

## Outputs

- `src/toolops/cli/` — the `toolops` entry point, registered as a console script in `pyproject.toml`.
- Commands: `serve`, `discover`, `register`, `eval`, `reject`, `approve`, `promote`, `rollback`, `inspect`.
- Human-readable output by default, `--json` for machine output.
- Meaningful exit codes: 0 success, nonzero for denied, conflict, and transport failures, mapped from the gateway's status codes.
- `tests/unit/test_cli.py` — command parsing and error mapping.
- `summaries/07-admin-cli.md`.

## Contract

1. **HTTP only.** The CLI never opens SQLite and never imports the registry. It is a client.
2. **No invented endpoints.** Every command maps to an existing gateway route. If a command has no route, report it as a blocker rather than adding one.
3. **Explicit generations.** `promote` and `rollback` send the expected pointer generation and surface a 409 as a distinct, named failure without retrying.
4. **Evidence shown, not hidden.** `inspect` surfaces the active version, generation, latest evidence, and any open drift findings.
5. **Secrets stay out of argv and logs.** Read the token from a file or environment variable; never echo it.
6. **Boundaries.** Do not modify `src/toolops/api`, `registry`, or `adapters` beyond a clearly flagged bug. Do not commit.

## What NOT to do

- Do not add a web UI, TUI, or dashboard.
- Do not write to the database directly.
- Do not retry a stale-generation conflict automatically.
- Do not swallow structured errors into a generic message.
- Do not commit.

## Summary and handoff

Write `summaries/07-admin-cli.md`: command inventory, exit-code map, which gateway routes were consumed, and any contract mismatch found. Do not commit; report to the PM.
