# Stage ownership and routing

Canonical shared reference for the native devflow Skills. Read this before
choosing a stage. Also read
[delivery selection](delivery-selection.md) before treating stage completion as
delivery or creating a PR. Do not copy these rules into a Skill.

## Stages and owners

| Stage | Owner | Native status (typical) |
|---|---|---|
| Read-only discovery/status | `devflow-status` | any |
| Intake/audit/classification/issue writes | `devflow-task` | `Backlog`/`Todo` |
| Read-only investigation/diagnosis | `devflow-implement` (investigate mode) | `Todo`/`In progress` |
| Design/spec/plan/change note | `devflow-design-plan` | `In progress` |
| Implementation/TDD/debug/refactor | `devflow-implement` (implement mode) | `In progress` |
| Independent review/validation | `devflow-review` | `In review` in the stated review context |
| Explicit delivery/PR/formal artifact delivery/close/termination | `devflow-deliver` | `In review` → `Done`/termination |
| Checkpoint/Task Manifest/handoff/resume | `devflow-checkpoint-resume` (Issue #4) | cross-stage persistence; does not change stage ownership |

`devflow-status` and `devflow-task` are existing Issue #2 Skills. The other
four are the Issue #3 stage Skills. `devflow-checkpoint-resume` is the Issue #4
cross-stage persistence Skill; it does not replace a stage owner.

## Stage completion and persistence

- Stage completion is not task completion and does not automatically invoke
  `devflow-deliver`.
- By default, a completed Lightweight/Standard task or stage records its result
  in the existing Issue snapshot and selected artifact/PR/evidence surface when
  authorized. Use Checkpoint, Task Manifest, and Handoff only when actual
  recovery/handoff need exists: cross-agent or cross-machine recovery, partial
  work that must survive a session, an existing Manifest that must remain
  consistent, or an explicit persistence request. Persistence does not imply a
  PR, full CI, review approval, merge readiness, or `Done`.
- For a task with a Task Manifest/checkpoint recovery summary, keep the full
  recovery contract: complete `completed`/`remaining`/`blockers`/`next`, matching
  structured Issue snapshot (`ISSUE_DRIFT`), exact revisions, and verified
  remote recovery where claimed.
- Use `devflow-deliver` for PR creation/state changes, push-only or formal
  artifact delivery, merge verification, or issue closure only when the user's
  explicit request and current authorization cover that operation. Stage
  completion alone is not integration intent.
- A PR is optional early collaboration only when explicitly requested. Before
  any CI-triggering PR action or remote branch push — including an ordinary task
  branch with no PR — identify and report the host project's CI policy and
  resource impact (see [delivery selection](delivery-selection.md)). Never edit
  host CI configuration.
- `In review` is a native lifecycle status, not proof of a particular review.
  Record the review scope in the Issue snapshot/next action when useful: design
  review, stage/implementation review, or final integration review. Design and
  stage reviews are on demand; final integration review is the exact-HEAD gate
  when integration or merge is pursued.

## Routing

An explicit invocation always wins. Otherwise:

- status / next / blocked / standup / capabilities → `devflow-status`;
- audit / ready / classify / create/update issue / bug follow-up →
  `devflow-task`;
- investigate / reproduce / root cause → `devflow-implement` investigate mode;
- design / spec / plan / change design → `devflow-design-plan`;
- implement / fix / refactor / continue coding → `devflow-implement` implement
  mode;
- review / validate / ready to merge → `devflow-review` with the stated scope;
- checkpoint / handoff / resume / save partial stage progress →
  `devflow-checkpoint-resume`;
- explicit Draft/Ready PR, push-only, formal design/investigation delivery,
  merge fact verification, or close → `devflow-deliver`.

If a request spans stages, start with the earliest incomplete stage. If still
ambiguous, ask one question; do not run two primary workflows.

## Review contexts and back-transitions

| Finding/event | Return to | Required before moving forward |
|---|---|---|
| Design review finding or new design evidence | `devflow-design-plan` | Revise artifact; re-approval/design review as risk requires; old design evidence is historical |
| Stage/implementation review finding or failing test | `devflow-implement` | Fix with regression proof; new exact HEAD; new review if substantive |
| Spec/design-level deviation | `devflow-design-plan` | Explicit approval/amendment; affected review/validation invalidated |
| Validation failure or stale evidence | `devflow-implement` or `devflow-design-plan` | Revalidate exact HEAD; final integration stale evidence blocks |
| New substantive commit after stage review | `devflow-review` (stage or final scope as applicable) | Re-review affected scope at new exact HEAD; earlier verdict is not integration readiness |
| Integration/Ready/merge gate | `devflow-deliver` and `devflow-review` | Exact-HEAD review/validation (reuse valid same-HEAD review), required checks, repository policy, separate merge authorization |

A stage review or design review is not final integration readiness. Final
integration verifies the exact HEAD and integration facts; it may reuse a valid
independent review at the same exact HEAD, acceptance scope, baseline, and risk
conditions rather than repeating it. No automatic advance to delivery, merge,
release, or close.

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
