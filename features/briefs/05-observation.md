# Inspect calls and detect drift

[Feature outcome](../05-observation.md) · Scenarios 8, 9

## Actor and inputs

Operator inspects structured events and metrics, then runs a pinned read-only probe against the active binding. Compare discovery, version, output schema and golden value to the approved baseline.

## Observable outcome

An operator can connect a behavioral regression to a specific binding and invocation history.

## Failure cases

An unreachable backend produces an availability signal. A schema-valid wrong result produces a behavioral signal. Redact credentials and payloads in both paths.

## Acceptance check

Inject a wrong but well-typed result. Find its failed golden assertion, version, suite and timestamp. Reconcile successful and failed calls with metrics.
