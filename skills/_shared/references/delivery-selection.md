# Stage completion, persistence, and delivery selection

Canonical shared reference for every native devflow Skill. Read this before
choosing a delivery mode or treating a completed stage as a delivery event. Do
not copy this selection table into a Skill.

## Three lifecycles and four dimensions

| Lifecycle | Authority | Meaning |
|---|---|---|
| Task | GitHub Issue lifecycle and current snapshot | What the task is, owner, current state, remaining work, blockers |
| Development | Agent + Git task branch | Investigation, design, approval, implementation, local checks, stage review, commits, checkpoints, handoffs |
| Integration | PR/CI plus merge authorization | Integratable delivery, review surface, required checks, merge |

Keep these dimensions distinct:

- **Task Type:** semantic work kind (Feature, Bug, Refactor, Design,
  Investigation), not a new native issue-type taxonomy.
- **Engineering Stage:** what is happening now (Investigation, Design, Plan,
  Implementation, Review, Validation).
- **Persistence:** local commit, remote checkpoint, Issue snapshot, manifest or
  handoff.
- **Final Delivery:** artifact/evidence delivery, push-only, Draft PR, Ready
  PR/integration, or release.

## Core rule

> Stage completion is not task completion, not a requirement to create a PR, and
> not a requirement to run full CI. Intermediate results default to the existing
> Issue snapshot and selected stage artifact; use Checkpoint, Task Manifest, and
> Handoff persistence only when actual recovery/handoff need exists or the user
> explicitly requests it. Only an explicit, authorized integration-delivery
> intent or explicit request for early collaboration defaults to a formal PR and
> integration validation.

A stage checkpoint may contain incomplete or not-yet-reviewed work. Record its
actual tests, review state, blockers, and remaining work; never call it
merge-ready, reviewed, integrated, or `Done`.

Definition of Done and Stop When Done are canonical in
[risk-matrix.md](risk-matrix.md). Validation uses the Risk-based,
Affected-based, and Stage-based dimensions and layered host CI expectations in
[risk-matrix.md](risk-matrix.md#validation-dimensions-and-layered-ci); Exact-HEAD
validation does not imply full-suite validation on every event. Reaching the
Definition of Done ends the task; do not add extra review rounds, documents,
tests, or reports for ceremony.

## Checkpoint, handoff, and delivery

| Surface | What it preserves/verifies | Not implied |
|---|---|---|
| Local commit | A revision on the task branch | Remote recovery, PR, CI, merge |
| Remote checkpoint | Git-persisted checkpoint plus manifest, verified at the remote | Stage/task completion, review approval, merge readiness, PR, `Done` |
| Handoff | Checkpoint-bound owner/continuation record via manifest-only persistence | Task completion, integration, CI, merge |
| Design-only / Investigation-only delivery | Approved artifact or evidence plus explicit closure decision | Code delivery, PR, merge |
| Draft PR | Optional early collaboration/visibility surface | Ready/review readiness, merge readiness, CI green, merge authorization |
| Ready PR / review surface | Author-requested review surface; post-Ready checks may still be running | Review approval, merge readiness, merge authorization |
| Merge readiness | Exact-HEAD review/validation, required checks pass or explicitly absent, repository policy, risk approvals, and separate merge authorization | Automatic merge, release/deploy, engineering acceptance |
| Release/deploy | Separate release authorization and process | Any earlier authorization |

## Default selection by situation

| Situation / result | Default persistence or delivery | PR? | CI expectation | Authorization note |
|---|---|---|---|---|
| Requirement analysis or existing-system audit | Investigation artifact/evidence + Issue snapshot; checkpoint only for recovery/handoff need or explicit request | No | No full remote CI by default; identify/report host policy for any remote push | Investigation authorization; no fix or merge implied |
| Architecture design or design change inside a larger task | Design/spec/plan artifact + Issue snapshot; checkpoint only for recovery/handoff need or explicit request | No | No full remote CI by default; identify/report host policy for any remote push | In-scope Standard design/planning covered by task authorization; High-risk or spec-level change needs approval |
| Partial implementation or milestone | Issue snapshot/selected evidence; checkpoint/manifest/handoff when actual recovery or handoff need exists | No, unless the user explicitly requests early collaboration | No full remote CI by default; any remote push may trigger host CI | Commit/push/checkpoint authorization; record incomplete facts honestly |
| Ordinary completed Lightweight/Standard task | Issue snapshot + Git/PR/CI/selected evidence | Only if explicitly requested | No full remote CI unless host policy or integration requires it | No forced manifest/handoff/report; follow the selected delivery mode |
| Agent A → Agent B handoff | Checkpoint plus manifest-only handoff persistence | No | No PR CI required; host branch-push CI policy still applies to pushes | Explicit handoff/push authorization and target bindings |
| Standalone Design-only or Investigation-only task | Artifact/evidence delivery plus explicit closure decision | No | No PR CI required | Design/investigation and closure authorization |
| Explicit early collaboration or Draft PR request | Draft PR as an optional surface | Yes, explicitly requested | Per host policy; identify/report impact; Draft is not automatically CI-free | Explicit PR authorization; merge remains separate |
| Ready PR / formal integration surface | Ready PR/open the review surface | Yes | Per host policy; post-Ready checks may still be running | Explicit Ready-PR authorization; no merge authorization required |
| Merge readiness / actual merge | Verified integration facts | Existing PR/merge path | Required checks pass or are explicitly absent; exact-HEAD evidence | Separate explicit merge authorization; High-risk human approval where required |
| Formal release | Release process/artifact | Not automatic | Release verification per host policy | Separate release/deploy authorization; merge/CI do not imply release |

## PR, push, and CI boundary

1. **Explicit intent for PR creation.** Create a PR only when there is explicit,
   user-stated integration-delivery intent or the user explicitly requests early
   collaboration (including a Design/Draft PR). Do not infer integration intent
   from stage completion. Changes to an existing PR's state/metadata (for
   example Draft→Ready, Ready→Draft, description/title maintenance, closing)
   follow the authorization for that operation and the CI-impact rule; they do
   not mechanically require a new integration-intent decision. Pushing a commit
   to an existing PR branch is governed by rule 5 and the existing push
   authorization.
2. **Every CI-triggering remote action needs impact awareness.** Before creating
   a PR, updating a PR branch, marking a PR Ready, withdrawing Ready, changing
   PR metadata/state, or pushing **any** task branch (including a branch with no
   PR), identify the host project's CI trigger policy and likely resource impact
   from project rules/docs and read-only inspection of CI configuration. Report
   what is known, unknown, and expected before writing. Do not equate “no PR”
   with “no CI”: an ordinary task-branch push may trigger CI under host policy.
3. **Never edit host CI.** DevFlow SOP must not modify a host project's CI
   workflow, ruleset, or trigger configuration. Host CI changes are a separate
   task in that host project.
4. **Draft PR is not automatically CI-free.** A host may run full CI on every
   PR, only on Ready, only on selected paths, on any branch push, on a PR-branch
   push, or not at all. Respect the project policy; do not hard-code one policy
   or globally forbid Draft CI.
5. **Pushing to an existing PR branch.** Such a push is an update to the PR
   branch for CI-impact purposes. It requires existing push authorization plus
   the CI-impact report; it does not require a fresh integration-intent decision
   unless that operation is otherwise uncovered.
6. **Policy facts versus new permission.** CI-policy/resource-impact
   identification is an information check within existing operation
   authorization, not a new permission gate. Do not re-ask an authorization
   already covered. If policy facts are unknown, report them; missing facts do
   not by themselves revoke a covered authorization. Ask one focused factual
   question only when needed to judge whether the operation fits project policy
   or its resource impact. A factual question is not a re-ask for permission. If
   a known policy requires an uncovered authorization or blocks the operation,
   stop and state the missing authorization; never edit CI configuration to
   avoid the gate.
7. **Ready PR is not Merge Ready.** Being Ready is a review-surface state; it
   does not require merge authorization, review approval, or completion of CI
   that only starts after Ready. Merge readiness independently requires
   exact-HEAD review/validation, required checks pass or explicitly absent,
   repository policy, risk approvals, and separate merge authorization.
8. **Integration gates stay intact.** Exact-HEAD review/validation, required
   checks, repository policy, risk approvals, and the separate merge gate are
   never weakened because a PR is Draft, because an earlier stage was reviewed,
   or because a task has no PR. CI green alone never authorizes merge, release,
   or engineering acceptance.
9. **No automatic integration or release.** Never auto-merge, auto-release,
   force-push, rewrite history, or delete recovery branches without separate
   explicit authorization.

## Review scopes

Review scope is a context label, not a new Skill, status, or mandatory
three-stage sequence:

| Review scope | Target | Verdict/use | Not implied |
|---|---|---|---|
| Design review | Design/spec/plan/change-note artifact SHA against its acceptance/risk contract | On-demand findings and revision/approval recommendation; no PR or base code diff required | Implementation authorization, code correctness, merge |
| Stage/implementation review | Exact implementation or checkpoint SHA against the risk-appropriate contract | On-demand stage quality/evidence verdict; may identify remaining work; no PR required | Final task acceptance, integration readiness, merge |
| Final integration review | Exact final PR/HEAD against complete task acceptance and required evidence | Integration gate at that exact revision; reuse a valid same-HEAD review and add only integration facts | Merge authorization, release, engineering acceptance by itself |

Design and stage reviews are on demand, not mandatory stages. When performed
for Standard/High-risk, they require a reviewer context independent of the
implementer. A new substantive commit invalidates affected review/validation
under the evidence contract. Final integration review verifies the exact HEAD
and integration facts; it may reuse an existing independent review when the
same exact HEAD, acceptance scope, relevant baseline, and risk conditions still
apply rather than repeating the same review.

## Authorization boundaries

Design approval, implementation authorization, PR/integration authorization,
merge authorization, and release/deploy authorization remain distinct. One user
instruction may explicitly bundle several operations and stages; record the
bundle and do not re-ask a checkpoint already covered. A generic “continue” or
“stage complete” prompt does not authorize a PR, merge, release, or destructive
operation. One explicit merge authorization covers merge readiness and merge
execution; verify preconditions once and do not ask for a second merge
confirmation.

## Project-level CI policy

Project policy is documentation/Skills-first:

- Host projects record CI trigger and resource rules in existing project
  rules/docs (for example `AGENTS.md`, `CLAUDE.md`, or project policy docs) and
  CI workflow files. Agents read these read-only.
- DevFlow SOP references that policy instead of imposing one, and never edits
  host CI configuration.
- No new `.devflow/config.json` field, CLI flag, parser, or provider framework
  is required for this rule. Add a minimal structured field only if later field
  evidence shows repeated agent misselection that documentation cannot solve.
