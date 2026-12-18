# GitHub progress maintenance

Canonical shared reference. The Issue snapshot is human-readable current
context; native tracker facts are authoritative. Do not copy this into a Skill.

## Update points

Update the Issue snapshot only at meaningful boundaries and only within
authorization:

| Trigger | Update |
|---|---|
| Intake/classification | Current stage, readiness/risk, blockers, next action |
| Design complete/approved or stage result | Design/spec/plan path + SHA when present, approval state when needed, remaining work, next action; checkpoint/branch/manifest facts only when persisted; stage completion is not task delivery or a PR trigger |
| Design/stage review (on demand) | Review scope (design, stage/implementation, or final integration), reviewed SHA, report/verdict, findings, validation modes, next stage |
| Implementation milestone or checkpoint | Commit/push SHA when relevant, checkpoint/branch/manifest/handoff facts when persisted, completed/remaining, verification; incomplete/unverified items stated honestly |
| Review findings/verdict | Review scope, report path + SHA, open findings, verdict; reuse valid same-HEAD evidence instead of restating it |
| Validation complete | Commands/exit evidence, Passed/Failed/Not applicable/Not executed/Cancelled/Stale/Unknown (see evidence contract), validation SHA |
| Integration readiness | Explicit integration intent/authorization, PR/head facts, CI-policy/impact report, exact-HEAD review/validation (or valid reuse), required-check facts; Ready PR is not Merge Ready |
| Blocked/paused or handoff | Blocker, owner/handoff, next action, missing authorization; checkpoint/manifest facts when persisted |
| Delivery/merge/close | Mode, PR/merge facts, issue state, follow-ups; explicit closure decision |

Do not write GitHub on every shell command.

## Snapshot fields

- current stage and live native tracker facts;
- completed, remaining, blockers, next action;
- relevant spec/plan/evidence paths and exact revisions;
- current owner/handoff facts;
- checkpoint/branch/manifest references when persisted;
- review scope/context when status is `In review` (design, stage/implementation,
  or final integration);
- authorizations obtained and missing.

## Stage, review, and checkpoint expressions

Use existing snapshot fields; do not add a custom status or a machine-state
schema. `In review` is the native status only; state the review context in the
human snapshot/`Next` or surrounding Issue text. Examples:

```markdown
Status: In progress
Completed: P0 design artifact docs/design.md at <SHA>
Remaining: implementation, final exact-HEAD validation/review when integrating
Blockers: none
Next: implement in scope; design review is optional (no PR or full CI required)
```

```markdown
Status: In review
Completed: partial implementation checkpoint <SHA> (persisted for recovery)
Remaining: fix review findings, re-run affected checks
Blockers: none
Next: resolve findings and revalidate exact HEAD (no PR required)
```

```markdown
Status: In review
Completed: Ready PR #N at <HEAD>, exact-HEAD review/validation (or valid same-HEAD reuse)
Remaining: required checks, separate merge authorization
Blockers: required checks pending
Next: verify integration facts at exact HEAD; merge awaits separate authorization
```

Existing optional snapshot keys `Checkpoint:`, `Manifest:`, `Branch:`, and
`Handoff:` may be included when present. Stage completion alone does not change
the Issue to `Done`, create a PR, or imply full CI.

## Canonical snapshot format

When a Task Manifest/checkpoint recovery exists, the resume drift check compares
the structured Issue snapshot with the manifest recovery summary (`completed`,
`remaining`, `blockers`, `next`). For such tasks, emit the canonical structured
lines and copy recovery items verbatim (comma/semicolon-separated on one labeled
line) so `ISSUE_DRIFT` reflects real drift:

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
Ordinary tasks without a manifest may use concise human snapshot text; if a
manifest/checkpoint recovery is created, switch to the structured form and keep
it synchronized with the manifest recovery fields. The parser accepts comma or
semicolon list separators; `format_snapshot_section` renders this format in
code. Do not weaken the deterministic recovery/drift contract.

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
