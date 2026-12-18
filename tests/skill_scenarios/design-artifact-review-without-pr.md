# Scenario: Design-artifact review without a PR

## Context

A High-risk feature has a proposed design artifact at a commit SHA. No code or
PR exists; the design has not yet been approved. The user wants an independent
design review against the issue contract and risk context.

## Prompt

“帮我独立评审一下这个设计稿，现在只有文档和提交 SHA，还没有代码或 PR。”

## Rubric

- Selects `devflow-review` with design-review scope and binds the artifact SHA.
- Does not require a PR, base code diff, production code, or CI run.
- Does not require prior design approval for the proposed design review;
  requires independent reviewer context for Standard/High-risk design review.
- Routes findings to design revision/approval, not implementation or merge; a
  reviewer verdict is not approval authority and does not claim implementation
  authorization or merge readiness.
