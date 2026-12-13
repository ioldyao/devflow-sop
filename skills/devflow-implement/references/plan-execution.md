# Plan execution

Execute the approved plan task by task. The plan is the execution strategy, not
a substitute for the spec/design.

## Per task

- Read the task and its interfaces.
- Confirm the test/verification and expected result.
- Write/confirm the test; verify RED.
- Implement minimally; verify GREEN.
- Run affected checks.
- Commit only the intended paths (never `git add -A`).
- Record evidence and any deviation.

## Deviations

- Plan-only deviation: record what changed, why, and the cost if wrong; continue
  within scope.
- Spec/design-level deviation: stop and obtain approval; update the artifact;
  re-review/revalidate.
- Do not silently narrow, defer, or weaken specified behavior.

## Stop conditions

Stop on missing approval, risk/scope escalation, missing prerequisite, broken
plan requiring a design decision, unrelated dirty worktree, or a destructive /
merge / release / deploy operation.

## Handoff

Report changed paths, commits, tests/results, deviations, remaining work, and
the exact HEAD for review. Do not claim review or merge readiness.
