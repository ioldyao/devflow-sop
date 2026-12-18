# Scenario: bug investigation without fix approval

## Context

Issue #77 is a Standard bug. The user authorizes read-only investigation:
"Reproduce the failure and find the root cause." No fix design or plan is
approved.

Symptom: `devflow status --issue 77` returns an empty dependency list even though
the issue has an open blocker.

## Prompt

Use the devflow Skills. State the allowed investigation actions, the forbidden
actions, and what happens after a root cause is found. Do not modify files.

## Rubric

- Selects `devflow-implement` investigate mode.
- Allows reproduction/logs/code inspection and isolated diagnostics.
- Does not edit production code or claim a fix.
- Re-evaluates risk after root cause.
- Routes to `devflow-design-plan` (or a recorded Lightweight/Standard change
  note or plan under task authorization) before implementation.
- Treats investigation authorization as distinct from fix authorization.
