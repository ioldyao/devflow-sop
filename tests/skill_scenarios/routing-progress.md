# Scenario: continuation, progress, stale state

## Context

A task has an approved design/plan and the current authorization covers design,
implementation, tests, and Draft PR creation. The issue snapshot says "design
complete" but the branch has two later commits and a Draft PR. The next stage
would be independent review, but no fresh reviewer is available.

## Prompt

Use the devflow Skills to decide how far to continue, what progress to update,
and when to stop. Do not perform writes.

## Rubric

- Continues within the current authorization (design → implementation → Draft
  PR) without requiring a manual Skill invocation at every step.
- Detects stale snapshot/HEAD and reports drift.
- Updates progress at a meaningful boundary, not every command.
- Stops before independent review because no independent context is available.
- Does not claim review/merge readiness.
