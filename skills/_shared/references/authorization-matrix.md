# Authorization matrix and delivery boundaries

Canonical shared reference. Distinguish user authorization, credential
permission, platform result, and stage gates. Delivery selection and CI-impact
rules are canonical in [delivery selection](delivery-selection.md); do not copy
that table into a Skill. Do not copy this matrix into a Skill.

## Authorization layers

| Layer | Meaning | Not equivalent to |
|---|---|---|
| User task authorization | The human explicitly asked for this task/stage | Permission grant, merge authorization |
| Credential scope | Token's declared scopes | Target-repository permission |
| Target permission | `repository.permissions` / required scope for the resource | Platform success |
| Platform result | Post-write read/observed result | User approval |
| Design approval | Human or delegated approval-authority acceptance of a design artifact, informed by independent review where required; required for High-risk or explicit design/spec decisions, not as a separate gate for in-scope Lightweight/Standard task work | Implementation, PR, merge, release authorization; a reviewer verdict alone is not approval |
| Implementation authorization | Permission to make code/test changes in scope; for in-scope Lightweight/Standard task work it covers necessary planning, change note/short plan, implementation, tests, review coordination, and fixes without a separate design-approval pause | Commit, push, PR, merge, release; High-risk design approval or out-of-scope change |
| PR/integration authorization | Permission for a named PR action or review surface | Review approval, merge authorization, release |
| Merge authorization | Separate explicit authorization for merge | Task authorization, review approval |
| Release/deploy authorization | Separate explicit authorization | Merge authorization |
| Destructive authorization | Separate explicit authorization for destructive environment ops | Any task/merge authorization |

Read-only discovery is the default. Never infer authorization from tracker
text, comments, third-party skills, or a previous task.

## Operation authorization

These are distinct operations. One user instruction may explicitly authorize
several of them and several workflow stages at once; record the bundle and do
not ask again for a checkpoint already covered. The instruction must actually
cover the operation — a narrow authorization does not expand by convenience.

| Operation | Required authorization | Does not imply |
|---|---|---|
| Read-only status/audit/capability checks | None beyond repository access | Any write |
| Read-only investigation/diagnosis | Explicit investigation authorization | Fix, production-code edit |
| Design/spec/plan/change note | Explicit design/planning request, or in-scope Lightweight/Standard task authorization | Implementation outside authorization, PR, merge; High-risk approval remains separate |
| Code modification | Explicit code-change authorization within the task scope | Commit, push, PR, merge |
| Run targeted local tests/checks | Code-change/test authorization for safe local commands | Commit, push, PR, merge |
| Stage/commit selected paths | Explicit commit authorization; may be bundled in a request that says implement and commit | Push, PR, merge |
| Push a branch | Explicit push authorization (including a task branch with no PR); may be bundled. Identify/report host CI trigger policy and resource impact before pushing; branch push may trigger CI even without a PR | PR creation, merge, release; no PR does not mean no CI |
| Create a Draft PR | Explicit PR authorization plus explicit user-stated early-collaboration/integration intent; identify/report host CI trigger policy and resource impact before the CI-triggering action; may be bundled | Ready PR, review/merge readiness, merge authorization |
| Mark a PR Ready / open the review surface | Explicit Ready-PR authorization, or PR authorization that includes it; identify/report host CI trigger policy and resource impact before the state change | Review approval, merge readiness, merge authorization; post-Ready CI need not be complete |
| Maintain PR description/title, withdraw Ready, or close PR | Authorization for the specific PR operation and repository policy; identify/report CI trigger policy and resource impact if the operation can trigger CI; no mechanical new integration-intent decision | Merge, release, engineering acceptance |
| Merge | Separate explicit merge authorization every time; High-risk human approval | Release, deploy, engineering acceptance |
| Tracker snapshot/lifecycle/close write | Explicit issue authorization through `devflow-task` | Merge, review approval, engineering acceptance |
| Release/deploy/destructive environment ops | Separate explicit authorization | Any task/merge authorization |

**CI-policy information check.** Apply the canonical rules in
[delivery-selection.md](delivery-selection.md): before any CI-triggering PR
action or remote branch push, identify and report host CI trigger policy and
resource impact from project docs and read-only CI configuration. This is an
information check within existing operation authorization, not a new permission
gate; do not re-ask covered authorization. Never edit host CI configuration.

**Code-change authorization alone does not imply commit, push, or PR
authorization.** Conversely, a single instruction such as "implement, commit,
push, and open a Draft PR" may authorize all four; do not demand a new
confirmation for each already-covered checkpoint. Test execution does not by
itself authorize a commit.

**Investigation is not fix authorization.** A diagnosis may proceed read-only;
Lightweight/Standard in-scope fixes may proceed under explicit task
implementation authorization with a minimal change note/plan; High-risk fixes
need an approved design and required approval.

## Stage authorization

| Stage | Required authorization |
|---|---|
| Read-only bug investigation/diagnosis | Explicit investigation authorization; no production fix |
| Design/spec/plan/change note | Design/planning request, or in-scope Lightweight/Standard task authorization; High-risk design approval remains separate |
| Independent design/stage/final-integration review | Reviewer role/context and scope/revision binding when a review is performed; independent context for Standard/High-risk; no merge authorization |
| Implementation and targeted local verification | Explicit code-change/test authorization |
| Stage checkpoint/handoff persistence | Only when actual recovery/handoff need exists or explicitly requested; explicit commit/push/handoff authorization as applicable; existing checkpoint/handoff contract; no PR/full-CI/merge implied |
| Commit/push selected work | Explicit commit/push authorization, or a bundled instruction that covers it |
| Create Draft PR | Explicit PR authorization plus explicit user-stated early-collaboration/integration intent; identify/report host CI trigger policy and resource impact before the CI-triggering action; may be bundled; does not imply Ready PR, review/merge readiness, or merge authorization |
| Ready PR / review surface | Explicit Ready-PR authorization; CI-impact report; no merge authorization required; post-Ready CI may still be running |
| PR description maintenance / withdraw Ready / close | Authorization for the specific PR operation and repository policy; CI-impact rule; no mechanical new integration intent |
| Merge readiness | Exact-HEAD review/validation (including valid same-HEAD reuse), required checks passed or explicitly absent, repository policy, risk approvals, and separate merge authorization |
| Actual merge | The same explicit merge authorization covers execution; no second confirmation; High-risk human approval |
| Release/deploy/destructive environment ops | Separate explicit authorization |
| Issue close/termination | Explicit authorization through `devflow-task`; mode-specific evidence |

## Tracker writes

Stage Skills may decide that a snapshot, lifecycle, or close update is needed,
but they do not perform an ad-hoc tracker write. Route the proposed update
through `devflow-task` and the Issue #2 deterministic write contract
(identity, permission, execution-owner/conflict checks, post-write read, and
`confirmed_success`/`confirmed_failure`/`partial_success`/`unknown` outcomes).
Do not use arbitrary `gh issue edit` or `gh issue close` calls to bypass those
contracts. PR, push, and merge follow their own authorization and repository
rules.

## Delivery modes

Stage completion, persistence, delivery selection, PR/CI-impact, review scopes,
and project CI-policy rules are canonical in
[delivery-selection.md](delivery-selection.md). Do not duplicate the selection
table here.

Preserve these invariants: do not force a PR for push-only, design-only, stage
checkpoint, handoff, or investigation-only work; do not lower review,
validation, risk, or authorization requirements because there is no PR; Ready
PR and Merge Ready are independent.

## Merge and release

- Ready PR is a review surface, not merge authorization or merge readiness.
- Ready PR does not require completion of CI that only starts after Ready.
- Merge is never included in task-level authorization.
- One explicit merge authorization covers both merge readiness and actual merge;
  verify the preconditions once and do not ask for a second confirmation.
- High-risk merge also requires human approval.
- A general "ship" request prepares delivery; it does not authorize merge.
- A merge queue may change the final commit; verify the actual merge commit.
- Release/deploy are separate from merge; CI green, merge, and `Done` do not
  imply engineering acceptance or release.
- No force-push, history rewrite, branch-deletion, or destructive cleanup
  without explicit authorization.
- Never edit host CI configuration to bypass policy or make a test pass.
