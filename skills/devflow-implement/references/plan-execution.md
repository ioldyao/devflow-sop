# Plan execution

Execute the risk-appropriate plan/change note task by task. For High-risk work
the design/plan must be approved first; in-scope Lightweight/Standard planning
is recorded under the task authorization. The plan is the execution strategy,
not a substitute for the spec/design.

## Per task

- Read the task and its interfaces.
- Confirm the risk-appropriate verification and expected result (targeted for
  Lightweight, regression/affected checks for Standard, required specialized
  checks for High-risk).
- Write/confirm a test when it adds real proof; avoid ceremonial RED/GREEN.
- Implement minimally; run affected checks.
- Reuse valid evidence at the same revision/scope instead of repeating it.
- Commit only the intended paths (never `git add -A`).
- Record evidence and any deviation.

## Deviations

- Plan-only deviation: record what changed, why, and the cost if wrong; continue
  within scope.
- Spec/design/acceptance-level deviation outside authorization: stop and obtain
  approval; update the artifact; re-review/revalidate affected scope.
- High-risk deviation: stop for the required approval.
- Do not silently narrow, defer, or weaken specified behavior.

## Stop conditions

Stop on missing required approval (High-risk/spec-level/out-of-scope), risk/scope
escalation, missing prerequisite, broken plan requiring a design decision,
unrelated dirty worktree, or a destructive / merge / release / deploy operation.
Stop when the Definition of Done in the risk matrix is met; do not add extra
verification or review rounds for ceremony.

## Handoff

Report changed paths, commits, tests/results, deviations, remaining work, and
the exact HEAD when review/integration is needed. Do not claim review or merge
readiness.
