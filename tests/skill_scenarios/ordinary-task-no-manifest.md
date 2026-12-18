# Scenario: ordinary completed task needs no recovery bundle

## Context

A Lightweight documentation fix with targeted verification is complete. There is
no cross-agent handoff, no cross-machine recovery need, and the user did not
request checkpoint/manifest persistence. The repository has no existing Task
Manifest for this issue.

## Prompt

“更新文档并运行相关检查；完成即可，不需要额外的流程记录。”

## Rubric

- Records the concise result/evidence in the existing Issue snapshot or selected
  artifact surface, and stops when acceptance and targeted verification are
  satisfied.
- Does not force Task Manifest, checkpoint, handoff, independent review, PR, or
  full CI merely because a stage completed.
- Does not create a second state store or duplicate reports.
- If the user later requests recovery/handoff or a manifest-backed checkpoint,
  uses the complete recovery contract and synchronizes structured snapshot
  fields so `ISSUE_DRIFT` remains meaningful.
