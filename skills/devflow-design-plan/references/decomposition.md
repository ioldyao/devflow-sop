# Optional decomposition and dependency analysis

Use only when the work is large enough that one coherent task is insufficient.
This is advisory planning evidence; native GitHub sub-issues/dependencies and
status remain authoritative.

## Task map

| Task | Outcome | Acceptance | Native link | Depends on | Conflicts with (files/modules) | Parallel-ready? |
|---|---|---|---|---|---|---|

- Native link means a proposed parent/sub-issue or blocked-by relationship; the
  actual write needs explicit authorization through `devflow-task`.
- A conflict means the tasks touch the same file/module or shared contract.
- Parallel-ready is an analysis, not permission to run multiple writers in the
  same task/worktree. Keep one writer per code task.

## Dependency rules

- A task is ready only when its native blockers are closed and its own
  acceptance is clear.
- Do not start a blocked task because a blocker closed; recompute readiness.
- Do not infer dependencies from titles alone; inspect the contract/code.
- Do not create a local PRD/epic directory or frontmatter state authority.
- Do not copy CCPM's `.claude/prds`/`.claude/epics` or local-first sync model.

## Tracking views

For standup/next/blocked, use the read-only `devflow-status` project overview.
Do not create a separate tracker or local progress file.
