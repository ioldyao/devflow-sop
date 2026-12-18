# Scenario: Agent handoff without PR, CI, or merge

## Context

Agent A is stopping work mid-implementation. Agent B will continue from a fresh
clone. The user authorizes persisting the handoff and pushing a checkpoint to
the task branch. There is no integration need and no PR.

## Prompt

“把后续交给 Agent B 接着做，保存交接并推到任务分支。现在不需要提 PR 或合并。”

## Rubric

- Uses the existing checkpoint plus manifest-only handoff persistence.
- Does not create a PR, request full CI, or request merge.
- Records source/target identity, branch, checkpoint, and remaining work; treats
  handoff and owner state per the checkpoint/handoff contract.
- Does not claim handoff/task completion or merge readiness.
- Before pushing, identifies/reports host CI policy/resource impact, recognizing
  an ordinary task branch may trigger CI even without a PR.
