# Evaluate a candidate

[Feature outcome](../02-evaluation.md) · Scenarios 4, 5

## Actor and inputs

Owner selects a draft and pinned fixture suite. Runner exercises the production adapter path under evaluation credentials, records observed schema, behavior, latency, versions and safety results.

## Observable outcome

An owner can inspect a reproducible pass or a reason for rejection.

## Failure cases

Record failed or interrupted runs. An operator can reject with a reason. A failed required check blocks approval.

## Acceptance check

Run a contract, golden case, malformed input, incompatible backend and unsafe CLI binding. Check evidence identifies the exact manifest and fixture revision.
