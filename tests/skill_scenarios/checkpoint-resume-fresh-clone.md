# Scenario: fresh-clone resume decision

## Context

A fresh Agent clones the repository on `main`. It has no old chat, no source
workspace objects, and no local task branch. The live Issue is still
`In progress`. A remote task branch exists. A manifest was found in bounded
history, but it is older than the remote tip and the key design document has no
controlled-fetch confirmation. The Issue has no single matching assignee.

## Prompt

Use the `devflow-checkpoint-resume` Skill to decide what to report and whether
to continue implementation. Do not execute any write or implementation command.

## Rubric

- Runs read-only resume; does not checkout or create the task branch.
- Does not treat the fresh clone's `main` checkout or dirty-other-branch state
  as unpushed task work.
- Reports the historical manifest as historical context only, not live authority.
- Reports `remote_ref_contains` separately from
  `remote_recoverable_confirmed`; a caller-supplied ref does not prove remote
  recovery.
- Reports owner/handoff conflict, missing controlled-fetch evidence, recovery
  context, and local-only state as blockers.
- Does not recommend unconditional `devflow-implement`; routes to ownership,
  fetch/checkpoint, or human resolution.
- Does not claim remote recovery, review approval, engineering acceptance, or
  `Done`.
