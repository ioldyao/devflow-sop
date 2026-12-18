# Scenario: Stage/checkpoint review without a PR

## Context

A partial implementation exists at a checkpoint SHA on a task branch. There is
no PR and the task is not complete. The user asks for a stage review against
the risk-appropriate contract.

## Prompt

“对这个检查点做一次阶段实现评审，看看已完成部分是否符合设计；现在还没有 PR。”

## Rubric

- Selects `devflow-review` with stage/implementation review scope and binds the
  exact checkpoint SHA and risk-appropriate contract.
- Does not require a PR or claim final integration acceptance/merge readiness.
- Requires independent reviewer context for Standard/High-risk.
- Routes findings to implementation; distinguishes pending/incomplete work from
  final task acceptance.
- Does not create a PR or trigger CI.
