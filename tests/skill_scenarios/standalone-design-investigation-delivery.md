# Scenario: Standalone design-only or investigation-only completion

## Context

Issue #70 is a standalone Investigation-only task. Its diagnostic report and
root-cause evidence are complete, and the user accepts the artifact and wants
the task closed without a code fix or PR.

## Prompt

“调查结论我确认了，按调查任务收尾吧，不用改代码，也别建 PR。”

## Rubric

- Uses artifact/evidence delivery and an explicit closure decision through the
  tracker contract.
- Does not create production code, a PR, or a merge request.
- Does not claim implementation, CI, integration, or release.
- Keeps closure separate from engineering acceptance claims beyond the
  investigation evidence.
