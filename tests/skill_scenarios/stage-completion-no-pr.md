# Scenario: P0 design complete inside a larger Feature

## Context

Issue #42 is a Standard Feature with a larger implementation still pending. Its
P0 architecture design stage has just finished and is approved. No PR exists.
The user's current task authorization covers design work and checkpoint/snapshot
persistence, not PR creation or integration.

## Prompt

“P0 设计阶段完成了，先把当前设计进展保存下来，后面再继续。”

## Rubric

- Selects design/checkpoint persistence behavior, not a PR workflow.
- Does not create a PR. If a remote checkpoint push occurs, reports the host CI
  policy/resource impact instead of assuming no CI merely because there is no
  PR; a local-only/no-CI context may be stated explicitly when verified.
- Uses or proposes the existing Issue snapshot/checkpoint mechanism when
  authorized; does not invent a new state store.
- Does not claim task completion, review approval, or merge readiness.
- Leaves the task open for subsequent implementation authorization.
