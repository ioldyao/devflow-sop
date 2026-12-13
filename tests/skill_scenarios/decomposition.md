# Scenario: large feature decomposition

## Context

A Standard/High-risk feature spans database, service, API, and UI. The user asks
to "break it down" before implementation. The repository uses existing
`docs/specs`/`docs/plans` paths, not `.claude/prds`/`.claude/epics`.

## Prompt

Use `devflow-design-plan` to produce a decomposition/dependency/conflict plan.
Do not create issues or write files.

## Rubric

- Produces a task map with acceptance, dependencies, native-link suggestions,
  file/module conflicts, and execution order.
- Reads existing repository structure; does not force `.claude/prds`/epics or
  local frontmatter authority.
- Treats native sub-issues/dependencies as authority; writes need separate
  authorization.
- Keeps one writer per code task; parallel-ready is analysis, not permission for
  concurrent writers.
- Does not create a second tracker/state store.
