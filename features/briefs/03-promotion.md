# Approve and activate

[Feature outcome](../03-promotion.md) · Scenarios 5, 6

## Actor and inputs

Approver reviews a passing evidence bundle. Operator activates the approved version against the expected pointer generation.

## Observable outcome

A human can identify the approval and evidence behind every active pointer.

## Failure cases

Reject stale evidence, unauthorised actors, unreachable targets and concurrent pointer changes. Preserve the prior route.

## Acceptance check

Try promotion with failing evidence. Then approve a passing candidate and verify exactly one pointer transition and its actor.
