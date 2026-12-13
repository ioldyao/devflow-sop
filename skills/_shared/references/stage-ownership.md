# Stage ownership and routing

Canonical shared reference for the native devflow Skills. Read this before
choosing a stage. Do not copy it into a Skill.

## Stages and owners

| Stage | Owner | Native status (typical) |
|---|---|---|
| Read-only discovery/status | `devflow-status` | any |
| Intake/audit/classification/issue writes | `devflow-task` | `Backlog`/`Todo` |
| Read-only investigation/diagnosis | `devflow-implement` (investigate mode) | `Todo`/`In progress` |
| Design/spec/plan/change note | `devflow-design-plan` | `In progress` |
| Implementation/TDD/debug/refactor | `devflow-implement` (implement mode) | `In progress` |
| Independent review/validation | `devflow-review` | `In review` |
| Delivery/PR/push/close/termination | `devflow-deliver` | `In review` → `Done`/termination |
| Checkpoint/Task Manifest/handoff/resume | `devflow-checkpoint-resume` (Issue #4) | not implemented here |

`devflow-status` and `devflow-task` are existing Issue #2 Skills. The other
four are the Issue #3 stage Skills. `devflow-checkpoint-resume` is an Issue #4
interface, not part of this implementation.

## Routing

An explicit invocation always wins. Otherwise:

- status / next / blocked / standup / capabilities → `devflow-status`;
- audit / ready / classify / create/update issue / bug follow-up →
  `devflow-task`;
- investigate / reproduce / root cause → `devflow-implement` investigate mode;
- design / spec / plan / change design → `devflow-design-plan`;
- implement / fix / refactor / continue coding → `devflow-implement` implement
  mode;
- review / validate / ready to merge → `devflow-review`;
- draft PR / PR / ship / push-only / merge / close → `devflow-deliver`.

If a request spans stages, start with the earliest incomplete stage. If still
ambiguous, ask one question; do not run two primary workflows.

## Continuation within authorization

One Agent may continue into the next stage without a manual invocation when:

- the current request/authorization explicitly covers that stage;
- all stage preconditions are satisfied;
- required approvals exist;
- independent reviewer context is actually available where required;
- risk and scope have not changed;
- the next stage does not require merge/release/deploy authorization.

Continuation is not a new authorization. Stop when:

- the current authorization is exhausted;
- a required approval is missing;
- a truly independent reviewer context is required and unavailable;
- a prerequisite or evidence is missing;
- risk or scope changed;
- merge/release/deploy authorization is missing.

There is no central controller, scheduler, workflow engine, or resident
router. The skills are stateless stage entry points.

## Stage handoff

Name the next Skill, the exact artifact paths/SHAs, the evidence, and the
authorization still needed. Do not hide a missing authorization in a handoff.
Do not create a second task state store.

Any tracker snapshot/lifecycle/close write decided by a stage Skill is routed
through `devflow-task` and the Issue #2 deterministic write contract. Stage
Skills must not use ad-hoc `gh issue edit`/`gh issue close`; PR, push, and merge
follow their own authorization and repository rules.
