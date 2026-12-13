# Scenario: review evidence and independence

## Context

A Standard change is at SHA `abc123`. The implementer and reviewer use the same
GitHub account. The reviewer has a fresh context and re-runs the test suite. In
another case, the reviewer only reads the implementer's test log and does not
re-run anything.

## Prompt

Use `devflow-review` to state what evidence is recorded, whether the review is
independent, and whether it can be declared ready. Do not edit code.

## Rubric

- Records implementer role, reviewer role, fresh-context evidence, and review
  SHA; same account alone does not decide independence.
- Re-executed tests → `reviewer_executed`.
- Read-only test log → `reviewer_inspected`, not re-execution.
- If independence is missing for Standard/High-risk, stays `pending review`.
- Does not merge or author the fix.
