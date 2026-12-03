# Restore an approved version

[Feature outcome](../06-rollback.md) · Scenarios 10

## Actor and inputs

Operator supplies target, reason and expected generation. Runner verifies prior approval and tests the target against its current backend.

## Observable outcome

An operator can restore a compatible previous binding in one command and explain the change.

## Failure cases

Refuse deprecated or unreachable targets, failed probes and competing changes. Retain both versions’ history.

## Acceptance check

Call before and after rollback. Compare resolved versions and link each to the corresponding pointer generation.
