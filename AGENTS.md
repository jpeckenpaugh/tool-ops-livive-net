# Working on Tool Ops

## Start here

Read the [README](README.md) for current implementation status and the relevant section of the [concept](concept.md) for design intent. Check the working tree and Git status before editing. The repository layout, manifest sketch, and stack in the concept are proposals. Consult its open questions and decision log before treating a design choice as settled.

For a build through architecture, use the [Tool Ops stage manager](instructions/meta/00-stage-manager.md) and its local build workflow.

## Working with references

Use the [reference guide](references/README.md) to find an example for the question at hand. Treat the reference checkouts as read-only research material during ordinary Tool Ops work. Change a submodule or its pin only when the task includes that change. Keep Tool Ops implementation in the parent repository. Instructions, build commands, dependencies, and test results inside each reference apply to that project.

## Adapting prior work

For a borrowed design, cite the upstream source in the change description. When copying or adapting code, identify its repository, pinned commit, and file path. Check the terms for that file and preserve applicable notices. If permission to reuse the code is unclear, resolve it before copying. Describe which behavior Tool Ops adopts and how the project verifies it.

## Verification and handoff

When implementing the [MCP integration tests](concept.md#mcp-test-backends), pin both server releases in the test setup and configure their endpoints and tool bindings outside the adapter. Exercise discovery and invocation through Tool Ops. Starting a server alone verifies only the fixture.

Tie implementation changes to the relevant acceptance scenario and exercise the corresponding Tool Ops entry point when available. Report what ran, where it ran, and any gaps. Distinguish observations from a sister project's tests from behavior verified in Tool Ops. Update the root README when implementation status or runnable commands change.
