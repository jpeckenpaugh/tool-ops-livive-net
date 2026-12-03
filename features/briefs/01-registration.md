# Register a version

[Feature outcome](../01-registration.md) · Scenarios 2, 3

## Actor and inputs

Owner supplies a versioned manifest, operator-approved binding and schemas. For MCP, discover and compare the advertised schema. For CLI, resolve a fixed executable profile and validate every argument slot.

## Observable outcome

An owner can retrieve an immutable draft and its backend identity after registration.

## Failure cases

Reject unknown profiles, embedded credentials, incompatible schemas and conflicting reuse of a version. Repeating identical registration returns the same draft.

## Acceptance check

Register one discovered MCP tool and one approved CLI profile. Read each draft back and verify that neither is routable.
