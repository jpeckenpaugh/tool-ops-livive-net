# Reproduce the lifecycle locally

[Feature outcome](../07-local-demo.md) · Scenarios 1, 11

## Actor and inputs

Developer starts the proposed Compose environment with isolated state and pinned fixtures, then uses the public admin and consumer entry points.

## Observable outcome

A new developer can repeat the demonstration from a clean checkout.

## Failure cases

Report missing pins, fixture readiness or transport incompatibility explicitly. Partial startup cannot satisfy the lifecycle check.

## Acceptance check

Repeat with a fresh volume. Compare discovery, normalized outputs, promotion, drift and rollback history while allowing generated IDs and timestamps to differ.
