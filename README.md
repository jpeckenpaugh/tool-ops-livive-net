# Tool Ops

Tool Ops is a self-hosted control plane for company-built tools. A team registers a version, evaluates it, approves it for use, and exposes it to agents through a common gateway. Hosted Model Context Protocol (MCP) servers and CLI programs perform the underlying work; Tool Ops owns the contract, registry, evaluation path, promotion gate, audit trail and rollback.

The delivered system is a FastAPI gateway, a SQLite registry, an evaluation worker, MCP and CLI adapters, and the `toolops` operator CLI. The HTTP surface is fixed and documented in [docs/api.md](docs/api.md). The design record is preserved in [concept.md](concept.md), [docs/architecture.md](docs/architecture.md), and the [design specification](tool-ops-mvp-design-specification-v0.0.1.pdf).

## Status

**Partially verified.** The system was verified on this host using the local `uv` + `uvicorn` path and the bundled stdio MCP fixture. The recorded verified snapshot is in [docs/verification-report.md](docs/verification-report.md).

- Acceptance scenarios 1–11: **10 pass, 1 not exercised, 0 fail**.
- Executable checks: **62 acceptance checks pass**; **51 unit tests pass**, with no failures or skips in the final run.
- Not verified: Docker Compose (scenario 1 was not exercised) and the live Everything and Time MCP servers.

The per-scenario method, evidence paths and limitations are in [docs/verification-report.md](docs/verification-report.md). The known issues below are the report's limitations carried forward.

## Prerequisites

- macOS or Linux.
- [`uv`](https://docs.astral.sh/uv/) on `PATH`.
- CPython 3.12, selected automatically by `.python-version`.
- Network access for the first `uv sync`.

## Install and run

Run every command from the repository root. `Tool Ops` resolves its configuration and runtime files relative to the current directory.

```sh
scripts/install.sh     # uv sync; generate audit key, tokens, CLI profile, rendered manifest
scripts/run.sh         # gateway at http://127.0.0.1:8080
```

`scripts/install.sh` writes `var/audit.key`, `configs/tokens.json`, `configs/profiles/verdict.json` and `configs/manifests/verdict-cli.yaml`. These are runtime files and are ignored by Git. The generated `configs/tokens.json` maps bearer tokens to principals, roles and scopes; use a token from that file for authenticated calls. `scripts/run.sh` refuses to start if any runtime file is missing.

Check the gateway with:

```sh
curl -fsS http://127.0.0.1:8080/healthz
```

Stop the gateway with Ctrl-C.

## Smoke check

`scripts/demo.sh` exercises the full lifecycle over HTTP: register → evaluate → approve → promote → invoke → drift → rollback → Time conversion → CLI verdict → policy denial. It starts and stops its own gateway if none answers on the configured URL, and reuses a running gateway otherwise.

It needs a fresh registry so generations start at zero. The simplest check is a fresh database and a non-default port:

```sh
TOOLOPS_DB=var/smoke.db TOOLOPS_PORT=8098 \
  TOOLOPS_URL=http://127.0.0.1:8098 scripts/demo.sh
```

If a gateway is already running on `TOOLOPS_URL`, the demo reuses it and the database must already be empty. The demo exits non-zero on the first failed request or assertion.

## Tests

```sh
uv run pytest          # 51 unit tests, including the MCP adapter through the stdio fixture
scripts/verify.sh      # 62-check acceptance run; evidence under var/verify08/
```

`scripts/verify.sh` resolves the verification snapshot at run time (HEAD by default) and accepts `--snapshot <ref>` or `TOOLOPS_VERIFY_SNAPSHOT` to reproduce a historical run. It starts its own gateways on ports 8095–8097 with throwaway databases, stops only the processes it started, and exits non-zero if any check fails. Its scenario 11 runs from a fresh `git clone` of the resolved snapshot and therefore needs network access.

## Operator CLI

`toolops` is an authenticated HTTP client; it never opens the registry. `serve` is the only command that starts the gateway process. Commands are `serve`, `discover`, `register`, `eval`, `reject`, `approve`, `promote`, `rollback` and `inspect`.

```sh
export TOOLOPS_URL=http://127.0.0.1:8080        # default
export TOOLOPS_TOKEN=tok_owner_example          # alice: owner + consumer
uv run toolops discover -a fixture-a
uv run toolops register configs/manifests/echo-fixture-a.yaml
uv run toolops eval echo 1.0.0
export TOOLOPS_TOKEN=tok_approver_example       # bob: approver
uv run toolops approve echo 1.0.0 --reason "goldens pass"
uv run toolops promote echo 1.0.0 --expected-generation 0
export TOOLOPS_TOKEN=tok_owner_example
uv run toolops inspect echo
```

Roles are separate: the owner token registers and evaluates, the approver token approves and promotes, and a principal cannot approve its own registration. The token names above come from `configs/tokens.example.json`, which `scripts/install.sh` copies to `configs/tokens.json`.

Add `--json` to any command for the gateway body verbatim. `inspect NAME` reads the consumer route, then the owner route for the active version, so its token needs both `consumer` and `owner` roles; `inspect NAME --version V` uses the owner route directly. There is no version-list route, and no `invoke` command — invocation is an HTTP call to `POST /tools/{name}/invoke`, described in [docs/api.md](docs/api.md).

Exit codes map from HTTP status: 0 ok, 1 transport, 2 usage, 3 401, 4 403, 5 404, 6 conflict, 7 422, 8 429, 9 backend (502/503/504), 10 server. A failed evaluation is a successful request (exit 0) whose body reports `status: failed`.

## Known issues

- **Docker Compose is authored but never built or run.** `Dockerfile` and `docker-compose.yml` exist as packaging; Compose parity is unverified and concept scenario 1 is recorded as not exercised.
- **The live Everything and Time MCP servers are unqualified.** They are configured as HTTP endpoint aliases but were never started. Scenarios 2, 9 and 11 use the local stdio fixture (`echo`, `convert_time`); no live-server coverage is implied.
- **HTTP `504 deadline_exceeded` and `429 quota_exceeded` are not exercised.** The stdio fixture has no delay knob, and no test exhausts the rate budget.
- **Deprecation and revocation are not implemented.** Version status supports them in storage, but no route sets them.
- **Secret-reference resolution and retry execution are not implemented.** `secret_refs` is validated but no secret is injected; the `retries` field is validated and every shipped manifest sets 0.
- **The CLI runner is in-process**, not a separate authenticated service. Compose declares a future runner service as scaffolding only.
- **Memory bounding is unverified on macOS.** The CLI sandbox provides rlimits, a process group and a minimal environment; `RLIMIT_AS`/cgroup memory limits are not enforced, and argv values are visible in the process table.

## Next actions

- Qualify the pinned Everything and Time server releases and exercise discovery and invocation through Tool Ops (D-PM-05).
- Build and run the Compose stack, then record scenario 1 (D-PM-04).
- Decide whether to implement deprecation/revocation, secret-reference resolution, retry execution and a separate runner service.
- Exercise `504` and `429` once a controllable fixture and rate budget exist.

## Tool lifecycle

A draft version moves through evaluation and approval before activation. The gateway records invocations so operators can monitor behavior, reject a candidate, or roll back to a previously approved version. See the [lifecycle](concept.md#7-lifecycle) and [acceptance scenarios](concept.md#10-acceptance-scenarios).

![A passing evaluation sends a draft to a human approver before activation. A failed check leads to a recorded rejection reason.](docs/imgs/promotion-gate.png)

## Repository guide

- [Agent instructions](AGENTS.md) cover working in this repository and attributing upstream work.
- [Concept](concept.md) records the problem, scope and design intent.
- [Architecture](docs/architecture.md) specifies module boundaries, contracts and state transitions.
- [API reference](docs/api.md) is the fixed HTTP surface.
- [Verification report](docs/verification-report.md) records the scenario evidence and limitations.
- [Build workflow](instructions/build/00-README.md) describes the stages from concept to documentation.
- [Reference guide](references/README.md) maps implementation questions to examples in the six reference projects.
- [PM log](summaries/pm-log.md) records this run's decisions and rulings; [summaries/](summaries/) holds the stage handoffs.

## Reference projects

The Git submodules under `references/` preserve the provenance of earlier work. They are independent projects available for inspection. Their code, dependencies, and tests belong to their respective upstream projects. Any adoption into Tool Ops is a separate change that identifies the source and the behavior being adopted.

The design documents can be read in a plain clone. To inspect one reference, initialize its pinned checkout from the repository root, for example:

```sh
git submodule update --init references/mo-lab-livive-net
```
