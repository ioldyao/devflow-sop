# GitHub progress maintenance

Canonical shared reference. The Issue snapshot is human-readable current
context; native tracker facts are authoritative. Do not copy this into a Skill.

## Update points

Update the Issue snapshot only at meaningful boundaries and only within
authorization:

| Trigger | Update |
|---|---|
| Intake/classification | Current stage, readiness/risk, blockers, next action |
| Design complete/approved | Design/spec/plan path + SHA, approval state, next stage |
| Implementation checkpoint | Commit/push SHA, completed/remaining, verification |
| Review findings/verdict | Review report path + SHA, open findings, verdict |
| Validation complete | Commands/exit evidence, passed/failed/unexecuted, validation SHA |
| Blocked/paused | Blocker, owner/handoff, next action, missing authorization |
| Delivery/merge/close | Mode, PR/merge facts, issue state, follow-ups |

Do not write GitHub on every shell command.

## Snapshot fields

- current stage and live native tracker facts;
- completed, remaining, blockers, next action;
- relevant spec/plan/evidence paths and exact revisions;
- current owner/handoff facts;
- authorizations obtained and missing.

## Canonical snapshot format

The resume drift check compares the parsed snapshot with the manifest recovery
summary (`completed`, `remaining`, `blockers`, `next`). Emit the canonical
structured lines and copy recovery items verbatim (comma/semicolon-separated on
one labeled line):

```markdown
## Current snapshot

Status: In progress
Owner: <actor>
Completed: <item 1>, <item 2>
Remaining: <item 1>, <item 2>
Blockers: <item 1>, <item 2>
Next: <single next action>
```

Do not put commas or semicolons inside an item; use separate items instead.
Prose bullets are allowed for humans but parse as opaque/unknown and will cause
`ISSUE_DRIFT` when compared with structured recovery items. The parser accepts
comma or semicolon list separators; `format_snapshot_section` renders this
format in code.

## Method

Use the existing Issue #2 tools through `devflow-task`'s write contract. A
stage Skill may decide that an update is needed, but it does not use an
arbitrary `gh issue edit`/`gh issue close` command. For example:

```bash
python3 .devflow/bin/devflow.py status --config <path> --issue <number> --json
python3 .devflow/bin/devflow.py issue update --config <path> --issue <number> \
  --snapshot-file <path> --expect-updated-at <timestamp> \
  --authorize --json
```

Show the human the proposed snapshot before a write unless the current task
already authorizes snapshot maintenance. Re-read after the write. If the update
fails, report the durable boundary; do not claim success. The `devflow-task`
contract owns repository identity, permission evidence, execution-owner and
conflict checks, optimistic concurrency, post-write verification, and the four
write outcomes (`confirmed_success`, `confirmed_failure`, `partial_success`,
`unknown`).

## Boundaries

- The Issue snapshot is not a machine state authority.
- The Task Manifest (#4) is checkpoint-bound historical recovery context, not
  live authority.
- Do not duplicate live status/type/risk/labels/dependencies/milestone/PR/CI in
  a local file.
- No local write queue, second state store, or scheduler.
- Issue #4 owns reliable remote checkpoint, Task Manifest, and handoff/resume.

## Stale state

If the Issue/PR has advanced since the last snapshot (updated_at, HEAD, review,
checks, status), re-read live facts, report the drift, and update at the next
meaningful boundary. Never overwrite live state from a stale snapshot.
