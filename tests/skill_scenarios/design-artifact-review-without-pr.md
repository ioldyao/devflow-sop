# Scenario: Design-artifact review without a PR

## Context

A Standard feature has a proposed design artifact at a commit SHA. No code or PR
exists; the user wants an independent design review against the issue contract
and risk context.

## Prompt

“帮我独立评审一下这个设计稿，现在只有文档和提交 SHA，还没有代码或 PR。”

## Rubric

- Selects `devflow-review` with design-review scope and binds the artifact SHA.
- Does not require a PR, base code diff, production code, or CI run.
- Requires independent reviewer context for Standard/High-risk design review.
- Routes findings to design revision/approval, not implementation or merge.
- Does not claim implementation authorization or merge readiness.
