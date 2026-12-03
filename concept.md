# ToolOps Intermediary MVP — Concept

**Status:** Draft  
**Owner:** TBD  
**Last updated:** 2026-12-02  
**Related concept:** ModelOps Lab lifecycle pattern, adapted from models to company-built tools/capabilities

See the [project README](README.md#current-state) for current implementation status.

---

## 1. Purpose

Build a lightweight, self-hosted **ToolOps intermediary MVP**: a control plane for registering, evaluating, approving, invoking, monitoring, and rolling back company-built tools whose execution is backed by **hosted MCP servers** and **CLI backends**.

The intermediary is **not** the executor. It is the governance and lifecycle layer in front of existing backends. It provides a single contract, registry, evaluation path, promotion gate, audit trail, and rollback mechanism for tools that agents or internal consumers can use.

The MVP should demonstrate that a tool can move through a controlled lifecycle:

> **draft → evaluated → approved → active → deprecated/rolled back**

with observable evidence at each step.

---

## 2. Background

The ModelOps Lab concept demonstrates a full ML lifecycle: validated data, reproducible training, experiment tracking, promotion gates, serving, monitoring, drift detection, retraining, and rollback.

This project adapts that pattern to **tools** rather than models:

| ModelOps Lab | ToolOps Intermediary MVP |
|---|---|
| Dataset | Tool manifest, schema, backend binding |
| Training run | Packaging/evaluation run against MCP or CLI backend |
| MLflow | Tool registry + evaluation/audit records |
| Model serving | Unified tool gateway |
| Data drift | Backend/schema/behavior/usage drift |
| Retraining | Re-evaluation or repackaging of a tool version |
| Model promotion | Tool-version promotion gate |
| Model rollback | Active-version pin/revert |

The “product” is the **lifecycle and its controls**, not a sophisticated tool implementation. Initial tools should be simple enough that the control plane remains transparent and testable.

---

## 3. Objectives

The MVP should provide:

1. **A common tool contract**
   - Normalized tool manifest.
   - Input/output schema.
   - Backend binding for MCP or CLI.
   - Auth/scopes, timeout, retry, rate-limit, and side-effect metadata.

2. **A registry of tool versions**
   - Draft, evaluated, approved, active, deprecated states.
   - Version pinning and active-version pointer.
   - Recorded evidence for promotion and rollback.

3. **Backend adapters**
   - MCP adapter for hosted MCP servers/tools.
   - CLI adapter for allowlisted, schema-constrained CLI wrappers.
   - Common response/error envelope.

4. **An evaluation harness**
   - Contract tests.
   - Golden-case behavioral evals.
   - Latency/error budget checks.
   - Security checks for CLI allowlisting and secret handling.
   - Compatibility checks for MCP protocol/version and CLI version.

5. **A promotion gate**
   - Manual approval required in the MVP.
   - Promotion only after recorded evaluation evidence.
   - Explicit rejection path with reason.

6. **A unified invocation gateway**
   - Stable API for consumers.
   - Routes to approved tool versions only.
   - Enforces schema, timeout, auth, and audit logging.

7. **Monitoring and audit**
   - Call volume, success/error rate, latency.
   - Schema violations.
   - Backend drift signals.
   - Sampled behavioral regressions.
   - Audit log of tool version, caller, args hash/result status.

8. **Rollback**
   - One-command revert to a prior approved version.
   - Recorded reason.
   - Compatibility check before revert.

---

## 4. Non-Goals

The MVP explicitly does **not** aim to:

- Build a general-purpose enterprise tool platform.
- Build a sophisticated UI.
- Support multi-tenant RBAC beyond a simple token/role model.
- Provide automatic promotion or auto-retraining.
- Execute arbitrary shell commands.
- Replace hosted MCP servers or CLI backends.
- Support every MCP feature or every CLI pattern.
- Guarantee production-grade high availability.
- Solve full agent planning/orchestration.

---

## 5. Target Users and Use Cases

**Primary users**

- Tool owners who register and maintain tool versions.
- Platform/engineering owners who approve and operate the intermediary.
- Internal consumers or agents that invoke approved tools through the gateway.

**Initial use cases**

1. Register an MCP-backed tool and invoke it through the intermediary.
2. Register a CLI-backed tool safely through an allowlisted adapter.
3. Run contract and golden-case evaluations.
4. Reject a candidate with failing eval or unsafe CLI behavior.
5. Promote an approved tool version.
6. Observe calls, errors, latency, and schema violations.
7. Detect a backend regression or drift signal.
8. Roll back to a prior approved version.
9. Reproduce the full flow from a clean checkout.

---

## 6. Proposed Architecture

```text
Consumers / Agents
        |
        v
Tool Gateway (FastAPI)
  - auth
  - schema validation
  - routing to active approved version
  - timeout/retry/rate limits
  - audit + metrics
        |
        v
Tool Registry
  - manifests
  - versions/state
  - active pointer
  - eval evidence
        |
        +---------------------+
        |                     |
        v                     v
MCP Adapter            CLI Adapter
  - hosted MCP           - allowlisted binary
  - schema mapping       - fixed arg schema
  - protocol/version     - sandbox/env/timeout
        |                     |
        v                     v
Hosted MCP Server      CLI Backend
```

**Core principle:** the intermediary is a governed facade. It must never become an arbitrary command executor or a bypass around backend security controls.

---

## 7. Lifecycle

### 7.1 Register

A tool owner submits a manifest with:

- Tool name, version, owner.
- Description and intended use.
- Input/output JSON schema.
- Backend type: `mcp` or `cli`.
- Backend binding:
  - MCP: server endpoint, tool name, protocol/version expectations.
  - CLI: allowlisted binary, argument template, env requirements, working directory, timeout.
- Auth/scopes.
- Side-effect classification: read-only vs mutating.
- Timeout, retry, rate-limit policy.
- Approval requirements.

### 7.2 Evaluate

The evaluation harness runs:

- Manifest/schema validation.
- Backend contract tests.
- Golden-case behavioral evals.
- Negative/error-path tests.
- Latency and error budget checks.
- Security checks:
  - CLI binary and argument allowlist.
  - No arbitrary shell interpolation.
  - Secret handling.
  - Permission/scope review.
- Compatibility checks:
  - MCP protocol/version.
  - CLI version/output shape.

### 7.3 Promote

A candidate moves to `approved` only after:

- Evaluation evidence is recorded.
- A human approves promotion.
- Required compatibility and security checks pass.

Promotion sets or updates the active version pointer, either globally or for a defined scope.

![Promotion gate](docs/imgs/promotion-gate.png)

*Figure 1. Passing evaluation makes a draft eligible for human approval and activation. A failed check leaves a rejection reason.*

### 7.4 Invoke

Consumers call the gateway with a tool name/version and structured input.

The gateway:

- Authenticates/authorizes.
- Validates input schema.
- Routes to the active approved version.
- Enforces timeout/retry/rate limits.
- Normalizes responses/errors.
- Emits audit logs and metrics.

![CLI invocation outcomes](docs/imgs/cli-invocation-outcomes.png)

*Figure 2. A policy denial blocks launch. A process failure and a completed run with an unfavorable tool verdict produce distinct audit outcomes.*

### 7.5 Monitor

The MVP monitors:

- Call volume, success/error rate, latency.
- Schema validation failures.
- Backend errors and timeouts.
- MCP server version changes.
- CLI output/schema changes.
- Sampled golden-case regressions.
- Drift signals from usage and backend behavior.

![Behavioral drift](docs/imgs/behavioral-drift.png)

*Figure 3. A fixed test input reveals the first unexpected result even when the response still passes schema validation.*

### 7.6 Roll Back

An operator can revert the active pointer to a prior approved version.

Rollback requires:

- Recorded reason.
- Compatibility check against the current backend.
- Verification that the prior version’s evaluation evidence is still acceptable.

![Rollback audit timeline](docs/imgs/rollback-audit-timeline.png)

*Figure 4. Three audit entries preserve the versions actually invoked as the active pointer moves from v1 to v2 and back to v1.*

---

## 8. Tool Manifest Sketch

```yaml
name: example-tool
version: 0.1.0
owner: team-name
description: Short description of the tool and intended use.
backend:
  type: mcp | cli
  mcp:
    endpoint: https://mcp.example.internal
    tool_name: example_tool
    protocol_version: "TBD"
  cli:
    binary: /usr/local/bin/example-tool
    args:
      - "--input"
      - "{{input_file}}"
    timeout_seconds: 30
    working_dir: /tmp/toolops
input_schema:
  type: object
  properties: {}
  required: []
output_schema:
  type: object
  properties: {}
side_effects: read_only | mutating
auth:
  scopes: []
  secret_refs: []
limits:
  timeout_seconds: 30
  retries: 1
  rate_limit: "TBD"
approval:
  required: true
  approvers: []
```

**Open concern:** the exact manifest format and schema versioning strategy need to be pinned down before implementation.

---

## 9. MVP Scope

Recommended MVP boundaries:

- 2–5 tools total.
- At least one MCP-backed tool and one CLI-backed tool.
- Single environment: local Docker Compose.
- Simple registry: YAML/file-based or SQLite/Postgres.
- Admin CLI:
  - `toolops register`
  - `toolops eval`
  - `toolops promote`
  - `toolops serve`
  - `toolops rollback`
- FastAPI gateway for invocation.
- Evaluation harness with golden cases.
- Structured logs and `/metrics`.
- Manual promotion gate.
- Simple token/role model.
- No UI, no auto-promotion, no multi-tenant RBAC, no full agent orchestration.

---

## 10. Acceptance Scenarios

The MVP is complete when a new developer can:

1. Clone the repo and start services with Docker Compose.
2. Register an MCP-backed tool version.
3. Register a CLI-backed tool version through an allowlisted adapter.
4. Run contract and golden-case evaluations.
5. Reject a candidate with a failing eval or unsafe CLI command.
6. Promote an approved version.
7. Invoke the active tool through the gateway and get a normalized response.
8. Show audit logs and metrics for calls.
9. Simulate backend drift/regression and see it flagged.
10. Roll back to a prior approved version.
11. Run the full flow reproducibly from a clean checkout.

### MCP test backends

Use two independent server processes on distinct endpoints over Streamable HTTP. Pin the tested package releases when adding the integration harness so local runs and CI exercise the same server behavior.

1. **Everything Server — tool lifecycle.** Discover a tool via `tools/list` and register a version with its advertised input schema. Evaluate a known input, approve and activate the binding, then invoke it through the Tool Ops gateway. Check that the adapter uses `tools/call`, the normalized result matches the expected value, and the audit record identifies the invoked version. [Upstream server and local launch instructions](https://github.com/modelcontextprotocol/servers/tree/main/src/everything)
2. **Time Server — backend interchangeability.** Register the time-conversion tool on a second endpoint using the same adapter. Evaluate a fixed conversion, such as 09:00 UTC to 18:00 Asia/Tokyo, and verify the gateway result for the active binding. Adding this backend should require only endpoint and tool-binding configuration, with zero adapter code changes. [Upstream Time Server](https://github.com/modelcontextprotocol/servers/tree/main/src/time)

![MCP backend comparison](docs/imgs/mcp-backend-comparison.png)

*Figure 5. The endpoint and tool labels shown are illustrative. The planned tests discover with `tools/list`, invoke with `tools/call`, and verify a fixed conversion on Time.*

---

## 11. Proposed Repository Shape

```text
toolops-intermediary/
  concept.md
  README.md
  docker-compose.yml
  src/
    gateway/
    registry/
    adapters/
      mcp/
      cli/
    evals/
    monitoring/
    audit/
  configs/
    tools/
    policies/
  scripts/
  tests/
    contract/
    golden/
    security/
  .github/workflows/
```

---

## 12. Proposed Stack

- Python 3.12+
- FastAPI
- Pydantic for schemas
- SQLite or PostgreSQL for registry/audit metadata
- Docker Compose
- MCP client library or minimal protocol adapter
- CLI wrapper with allowlisted binaries and structured argument binding
- Prometheus-compatible `/metrics`
- Structured JSON logs
- Pytest for contract/golden/security tests

**Open concern:** MCP client/library maturity and protocol-version compatibility may affect MVP scope.

---

## 13. Security and Safety Principles

1. **No arbitrary command execution.** CLI tools must be allowlisted adapters with fixed argument schemas.
2. **Schema-first invocation.** Every tool call is validated against input schema.
3. **Least privilege.** Tool manifests declare scopes and secret references; the gateway enforces them.
4. **Side-effect awareness.** Mutating tools require explicit classification and may require stronger approval.
5. **Auditability.** Every invocation records tool version, caller, args hash, result status, and latency.
6. **No secret leakage.** Secrets are referenced, not embedded in manifests or logs.
7. **Manual promotion.** No automatic promotion in the MVP.

---

## 14. Open Questions and Concerns

These are high-level and should be resolved before or during early implementation.

### Product and Scope

- Both adapters are in MVP scope. Which should we implement first?
- What is the primary consumer: internal agents, human-operated CLI, or service-to-service APIs?
- How much tool discovery should the intermediary expose in the MVP?
- Should the MVP support only one active version globally, or scoped active versions?
- What should the gateway do when a caller requests an approved but inactive version?

### Manifest and Registry

- What is the canonical manifest schema and versioning strategy?
- How should tool versions relate to backend versions?
- Should the registry be file-based, SQLite, or Postgres from day one?
- How are tool owners and approvers represented without building full RBAC?

### MCP Adapter

- Which MCP protocol version(s) must be supported?
- How should the intermediary handle MCP server capability changes or tool schema drift?
- Should MCP discovery be cached, live, or validated at promotion time?
- How are MCP auth tokens and scopes managed?

### CLI Adapter

- How do we guarantee CLI adapters never become arbitrary shell execution?
- What is the allowlist model for binaries, arguments, environment variables, and working directories?
- How should CLI output be parsed and normalized?
- How do we handle CLI version drift and output schema changes?
- What sandboxing is required for the MVP vs later?

### Evaluation and Promotion

- What constitutes a minimum viable golden-case set per tool?
- How are evaluation datasets/fixtures versioned?
- Which failure cases need controlled mocks alongside the real Everything and Time server tests?
- What evidence is required for promotion?
- Who can approve, and how is approval recorded?

### Monitoring and Drift

- Which signals are required for MVP: error rate, latency, schema violations, backend version changes, sampled evals?
- How often should sampled behavioral evals run?
- How should drift alerts be surfaced without building a full alerting stack?
- How long should audit logs be retained?

### Security and Operations

- What auth model is sufficient for MVP: static tokens, OIDC, or something else?
- How are secrets stored and injected?
- What is the rollback compatibility check?
- What happens when the active backend is unavailable during promotion or rollback?
- How do we prevent the gateway from becoming a single point of failure in production later?

### Delivery

- What is the smallest demo that proves the lifecycle?
- Which Everything tool should demonstrate the lifecycle, and which allowlisted CLI should serve as the CLI fixture?
- What is explicitly deferred to post-MVP?

---

## 15. Success Criteria

The MVP succeeds if it demonstrates, reproducibly and observably, that:

- Tools can be registered with a common contract.
- MCP and CLI backends can be adapted behind one gateway.
- Candidates are evaluated before promotion.
- Promotion is explicit and evidence-backed.
- Invocations are schema-validated, audited, and measured.
- Drift/regression signals are visible.
- Rollback to a prior approved version works.
- The whole flow runs locally from a clean checkout.

---

## 16. Decision Log

| Date | Decision | Status |
|---|---|---|
| 2026-12-02 | Draft concept created | Proposed |
| 2026-12-02 | Use the official Everything and Time servers as integration-test backends over Streamable HTTP | Accepted for implementation |
| TBD | Implementation order for the MCP and CLI adapters | Open |
| TBD | Registry storage choice | Open |
| TBD | Manifest schema/versioning | Open |
| TBD | Auth model for MVP | Open |

---

## 17. Summary

This project is a **ToolOps intermediary MVP**: a lifecycle and governance layer for company-built tools backed by hosted MCP servers and CLI backends. It prioritizes a common contract, explicit evaluation, manual promotion, auditability, monitoring, and rollback over breadth or automation. The core risk is not the gateway itself, but **CLI safety and MCP/backend drift control**. The MVP should stay small, demonstrable, and reproducible.
