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
| Design approval | Human or delegated approval-authority acceptance of a design artifact, informed by independent review where required | Implementation, PR, merge, release authorization; a reviewer verdict alone is not approval |
| Implementation authorization | Permission to make code/test changes in scope | Commit, push, PR, merge, release |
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
| Design/spec/plan/change note | Design/planning authorization | Implementation, PR, merge |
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

**CI-policy information check.** Before any CI-triggering PR action — creating a
PR, updating a PR branch, Draft→Ready, Ready→Draft, or another PR
metadata/state change — or any remote branch push, identify the host project's
CI trigger policy and likely resource impact from project rules/docs and
read-only CI configuration; report known/unknown/expected. Never edit host CI
configuration. This check is within the existing operation authorization, not a
new permission gate: do not re-ask a covered authorization. Missing policy facts
are reported and do not by themselves revoke covered authorization; ask one
focused factual question only when needed to judge policy fit/impact, and stop
if a known policy requires an uncovered authorization or blocks the operation.
A factual question is not a re-ask for permission.

**Code-change authorization alone does not imply commit, push, or PR
authorization.** Conversely, a single instruction such as "implement, commit,
push, and open a Draft PR" may authorize all four; do not demand a new
confirmation for each already-covered checkpoint. Test execution does not by
itself authorize a commit.

**Investigation is not fix authorization.** A diagnosis may proceed read-only;
a fix needs the risk-appropriate approved change note/short plan/spec-plan or
design.

## Stage authorization

| Stage | Required authorization |
|---|---|
| Read-only bug investigation/diagnosis | Explicit investigation authorization; no production fix |
| Design/spec/plan/change note | Design/planning authorization |
| Independent design/stage/final-integration review | Reviewer role/context and scope/revision binding; independent context for Standard/High-risk; no merge authorization |
| Implementation and targeted local verification | Explicit code-change/test authorization |
| Stage checkpoint/handoff persistence | Explicit commit/push/handoff authorization as applicable; existing checkpoint/handoff contract; no PR/full-CI/merge implied |
| Commit/push selected work | Explicit commit/push authorization, or a bundled instruction that covers it |
| Create Draft PR | Explicit PR authorization plus explicit user-stated early-collaboration/integration intent; identify/report host CI trigger policy and resource impact before the CI-triggering action; may be bundled; does not imply Ready PR, review/merge readiness, or merge authorization |
| Ready PR / review surface | Explicit Ready-PR authorization; CI-impact report; no merge authorization required; post-Ready CI may still be running |
| PR description maintenance / withdraw Ready / close | Authorization for the specific PR operation and repository policy; CI-impact rule; no mechanical new integration intent |
| Merge readiness | Exact-HEAD review/validation, required checks passed or explicitly absent, repository policy, risk approvals, and separate merge authorization |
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
