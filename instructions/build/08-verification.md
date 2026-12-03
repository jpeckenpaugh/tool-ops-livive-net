# Stage 08 — Verification

## Role / Purpose

Gather bounded, evidence-backed evidence that the delivered system matches the approved specifications. Derive the checklist from the eleven concept scenarios, exercise the running system, and produce a pass/fail report. Do not repair, redesign, or extend the implementation.

## Inputs

- `concept.md` §10 — the eleven acceptance scenarios
- `features/briefs/*.md`
- `docs/architecture.md` — error mapping, audit fields, walkthroughs
- `environment-notes.md`
- `summaries/06-implementation.md`, `summaries/07-admin-cli.md`
- `summaries/pm-log.md` — D-PM-04 and D-PM-05 define what is in and out of scope

## Outputs

- `docs/verification-report.md` — one row per check: requirement reference, method, evidence, pass/fail, notes.
- `tests/acceptance/` — the executable checks you author to gather evidence.
- `scripts/verify.sh` — one command that starts the system, runs the acceptance suite, and writes the report inputs.
- `summaries/08-verification.md`.

## Contract

1. **Derive, don't receive.** Build the checklist from the approved specifications. Do not ask another role for it.
2. **Eleven rows minimum.** Every concept scenario 1–11 appears, with the feature brief that owns it. Flag any scenario you could not exercise.
3. **Evidence per result.** Command, request ID, response, and the audit or metric record that supports the verdict. No verdict without evidence.
4. **Distinguish outcomes.** A policy denial, an unreachable backend, and a successful call carrying an unfavorable domain verdict are three different results. Do not collapse them.
5. **You may write tests, never application code.** If a check fails, record the failure and stop. Do not fix it.
6. **State limitations honestly.** Compose is not exercised on this host (D-PM-04). Real Everything and Time are not qualified (D-PM-05). Say so in the report rather than implying coverage.
7. **Boundaries.** Do not modify `src/`, `configs/`, or `docs/architecture.md`. Do not commit.

## What NOT to do

- Do not loop on failures or repair code.
- Do not mark a check passed on inspection alone when it needs a call.
- Do not claim Docker or live MCP coverage you did not exercise.
- Do not commit.

## Summary and handoff

Write `summaries/08-verification.md`: checklist provenance, method, pass/fail counts, every failure with its evidence, and the limitations recorded above. Do not commit; report to the PM.
