# Stage 09 — Documentation

## Role / Purpose

Close out the run and record the delivered state accurately. This stage does not repair or redefine upstream work.

## Inputs

- `concept.md`, `features/briefs/*.md`, `docs/architecture.md`
- Implementation: `src/`, `scripts/`, `configs/`, `docker-compose.yml`
- `docs/verification-report.md`
- All stage summaries in `summaries/`
- `summaries/pm-log.md`

## Outputs

- `README.md` — what the project is, how to install, how to run, how to verify, current status, known issues, verification results as delivered, next actions.
- `summaries/09-documentation.md`.

## Contract

1. **README is the entry point.** A new developer must be able to go from clone to a running gateway and a passing smoke check using only the README.
2. **Record status as delivered.** Draft, partially verified, or verified — say which, and against what.
3. **Known issues come from the report.** Copy the failures and limitations from `docs/verification-report.md`; do not soften them.
4. **Verification results are quoted, not invented.** If a scenario was not exercised, write that.
5. **Preserve the design record.** Keep the concept, architecture, and summaries linked; do not prune them.
6. **Boundaries.** Do not fix code, add features, or edit prior summaries. Do not commit.

## What NOT to do

- Do not document features that were not built.
- Do not omit the deferred qualifications (Compose parity, live MCP release pairing).
- Do not present planned work as delivered work.
- Do not commit.

## Summary and handoff

Write `summaries/09-documentation.md`: status, known issues, verification results referenced, and recommended next actions. Do not commit; report to the PM.
