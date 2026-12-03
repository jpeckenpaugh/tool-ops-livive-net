# Tool Ops

Tool Ops is a proposed self-hosted control plane for company-built tools. A team registers a version, evaluates it, approves it for use, and exposes it to agents through a common gateway. Hosted Model Context Protocol (MCP) servers and CLI programs perform the underlying work.

- [Read the concept (PDF, 14 pages)](concept.pdf) for the problem Tool Ops addresses and how a team evaluates, approves, and rolls back a tool version.
- [Review the design specification (PDF, v0.0.1, 13 pages)](tool-ops-mvp-design-specification-v0.0.1.pdf) for the proposed architecture, acceptance scenarios, and six decisions awaiting review.

## Current state

The architecture is awaiting human review. The registry, evaluation runner, and gateway are planned components. The repository has no Tool Ops build or test command yet.

## Planned MCP integration tests

The official Everything Server will stand in for a hosted tool backend over Streamable HTTP. The Time Server will exercise the same adapter against a second endpoint. Integration work will pin and launch both servers as test dependencies. See the [MCP test scenarios](concept.md#mcp-test-backends) for the expected behavior.

## Tool lifecycle

A draft version moves through evaluation and approval before activation. The gateway records invocations so operators can monitor behavior, deprecate a version, or roll back to a previously approved version. See the proposed [lifecycle](concept.md#7-lifecycle) and [acceptance scenarios](concept.md#10-acceptance-scenarios).

![A passing evaluation sends a draft to a human approver before activation. A failed check leads to a recorded rejection reason.](docs/imgs/promotion-gate.png)

## Repository guide

- [Agent instructions](AGENTS.md) cover working in this repository and attributing upstream work.
- [MVP concept](concept.md) describes the proposed contracts, architecture, scope, and open questions.
- [Design workflow](instructions/build/00-README.md) describes the stages from concept to architecture review.
- [Reference guide](references/README.md) maps implementation questions to examples in the six reference projects.

## Reference projects

The Git submodules under `references/` preserve the provenance of earlier work. They are independent projects available for inspection. Their code, dependencies, and tests belong to their respective upstream projects. Any adoption into Tool Ops is a separate change that identifies the source and the behavior being adopted.

The design documents can be read in a plain clone. To inspect one reference, initialize its pinned checkout from the repository root, for example:

```sh
git submodule update --init references/mo-lab-livive-net
```
