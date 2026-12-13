# Authorization matrix and delivery modes

Canonical shared reference. Distinguish user authorization, credential
permission, platform result, and stage gates. Do not copy it into a Skill.

## Authorization layers

| Layer | Meaning | Not equivalent to |
|---|---|---|
| User task authorization | The human explicitly asked for this task/stage | Permission grant, merge authorization |
| Credential scope | Token's declared scopes | Target-repository permission |
| Target permission | `repository.permissions` / required scope for the resource | Platform success |
| Platform result | Post-write read/observed result | User approval |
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
| Design/spec/plan/change note | Design/planning authorization | Implementation |
| Code modification | Explicit code-change authorization within the task scope | Commit, push, PR, merge |
| Run targeted local tests/checks | Code-change/test authorization for safe local commands | Commit, push, PR, merge |
| Stage/commit selected paths | Explicit commit authorization; may be bundled in a request that says implement and commit | Push, PR, merge |
| Push a branch | Explicit push authorization; may be bundled in the same instruction | PR creation, merge |
| Create/update a Draft PR | Explicit PR authorization; may be bundled | Ready PR, review/merge readiness |
| Mark a PR Ready / open the review surface | Explicit Ready-PR authorization, or PR authorization that includes it | Review approval, merge readiness, merge authorization |
| Merge | Separate explicit merge authorization every time; High-risk human approval | Release, deploy, engineering acceptance |
| Tracker snapshot/lifecycle/close write | Explicit issue authorization through `devflow-task` | Merge, review approval, engineering acceptance |
| Release/deploy/destructive environment ops | Separate explicit authorization | Any task/merge authorization |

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
| Implementation and targeted local verification | Explicit code-change/test authorization |
| Commit/push selected work | Explicit commit/push authorization, or a bundled instruction that covers it |
| Independent review | Reviewer role/context; no merge authorization |
| Draft PR | Explicit PR authorization; no merge authorization |
| Ready PR / review surface | Explicit Ready-PR authorization; no merge authorization required |
| Merge readiness | Exact-HEAD review/validation, required checks, risk approvals, repository policy, and separate merge authorization |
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

| Mode | Required evidence | Not implied |
|---|---|---|
| Draft PR | Repository/base/head identity; task-level PR authorization | Ready/review readiness, merge readiness, CI green, merge authorization |
| Ready PR / review surface | Explicit Ready-PR authorization; repository/base/head identity; current summary and known blocking facts. Review/validation may still be pending; CI that only starts after Ready may still be running | Review approval, merge readiness, merge authorization |
| Merge readiness | Exact-HEAD review/validation; required checks passed or explicitly absent; repository policy; risk approvals; separate merge authorization | Automatic merge, release/deploy |
| Actual merge | The same explicit merge authorization covers execution; repository policy; High-risk human approval; no second merge confirmation | Release/deploy, engineering acceptance |
| Push-only | Explicit push-only authorization; exact-HEAD review/validation per risk; remote SHA verification | PR, merge, release |
| Design-only | Approved design/spec/plan artifact and closure decision | Code, merge |
| Investigation-only | Reproduction/root-cause evidence and risk re-evaluation | Fix, merge |
| Not planned / Duplicate | Explicit termination authorization; duplicate reference where applicable | Implementation |

Do not force a PR for push-only, design-only, or investigation-only work. Do
not lower review/validation/risk requirements because there is no PR.

## Merge and release

- Ready PR is a review surface, not merge authorization.
- Merge is never included in task-level authorization.
- One explicit merge authorization covers both merge readiness and actual merge;
  verify the preconditions once and do not ask for a second confirmation.
- High-risk merge also requires human approval.
- A general "ship" request prepares delivery; it does not authorize merge.
- A merge queue may change the final commit; verify the actual merge commit.
- Release/deploy are separate from merge.
- No force-push, history rewrite, branch-deletion, or destructive cleanup
  without explicit authorization.
