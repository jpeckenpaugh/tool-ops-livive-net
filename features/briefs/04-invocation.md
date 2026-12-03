# Invoke the active binding

[Feature outcome](../04-invocation.md) · Scenarios 7

## Actor and inputs

Agent sends a scoped token, tool name, structured input and optional version assertion. Gateway resolves one binding and dispatches through MCP or CLI.

## Observable outcome

A consumer receives a schema-checked result identifying the version that handled the call.

## Failure cases

Deny inactive pins, missing scope, invalid input and disallowed CLI arguments before dispatch. Normalize timeout, invalid output and transport failure.

## Acceptance check

Compare envelopes for a successful MCP call and a CLI call carrying an unfavorable domain verdict. Assert a forbidden CLI request starts zero processes.
