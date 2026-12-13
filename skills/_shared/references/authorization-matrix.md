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

## Stage authorization

| Operation | Required authorization |
|---|---|
| Read-only status/audit/capability checks | None beyond repository access |
| Read-only bug investigation/diagnosis | Explicit investigation authorization; no production fix |
| Design/spec/plan/change note | Design/planning authorization |
| Code changes, tests, local commits | Task-level code authorization |
| Push / Draft PR / PR | Task-level push/PR authorization, or explicit mode |
| Independent review | Reviewer role/context; no merge authorization |
| Merge | Separate explicit authorization every time; High-risk human approval |
| Release/deploy/destructive environment ops | Separate explicit authorization |
| Issue close/termination | Explicit authorization; mode-specific evidence |

**Investigation is not fix authorization.** A diagnosis may proceed read-only;
a fix needs the risk-appropriate approved change note/spec/plan.

## Delivery modes

| Mode | Required evidence | Not implied |
|---|---|---|
| Draft PR | Repository/base/head identity; task-level PR authorization | Review readiness, merge readiness, CI green |
| PR-based | Exact-HEAD review/validation, required checks, separate merge authorization | Release/deploy |
| Push-only | Explicit push-only authorization; exact-HEAD review/validation per risk; remote SHA verification | PR, merge, release |
| Design-only | Approved design/spec/plan artifact and closure decision | Code, merge |
| Investigation-only | Reproduction/root-cause evidence and risk re-evaluation | Fix, merge |
| Not planned / Duplicate | Explicit termination authorization; duplicate reference where applicable | Implementation |

Do not force a PR for push-only, design-only, or investigation-only work. Do
not lower review/validation/risk requirements because there is no PR.

## Merge and release

- Merge is never included in task-level authorization.
- High-risk merge also requires human approval.
- A general "ship" request prepares delivery; it does not authorize merge.
- A merge queue may change the final commit; verify the actual merge commit.
- Release/deploy are separate from merge.
- No force-push, history rewrite, branch-deletion, or destructive cleanup
  without explicit authorization.
