# Issue #14 — stage completion, checkpoint delivery, and integration boundaries

Status: **DRAFT — contract audit complete; independent design review pending;
no implementation authorized.** This design is based on `origin/main` at
`72ba24fd25a46a06c573efc2f051ab2fdddb261f` and Issue
[#14](https://github.com/ioldyao/devflow-sop/issues/14).

Risk classification: **Standard**. The change amends Skill and shared-reference
contracts, documentation, and behavior scenarios; it changes no runtime code,
Task Manifest schema, project config schema, CLI, persisted data, or host CI
configuration. Per the risk matrix it still requires a risk-appropriate approved
design, independent review, and focused verification. The design records the
semantic classification; no native label/field write is made by this document.

> **Issue #16 clarification (2026-12-18):** this historical Issue #14 design is
> further refined by the agile-delivery contract revision:
> [`risk-matrix.md`](../../skills/_shared/references/risk-matrix.md),
> [`delivery-selection.md`](../../skills/_shared/references/delivery-selection.md),
> [`stage-ownership.md`](../../skills/_shared/references/stage-ownership.md), and
> [`evidence-contract.md`](../../skills/_shared/references/evidence-contract.md).
> Checkpoint/manifest/handoff persistence is used by actual recovery need,
> design/stage reviews are on demand, and valid same-HEAD review may be reused
> for final integration. The original Issue #14 decision record is preserved.

## 1. Problem

A real-project Preview trial exposed an ambiguity in the current delivery
contract. The capabilities already exist — Investigation-only, Design-only,
Push-only, Checkpoint, Handoff, Draft PR, Ready PR, independent review, and
separate merge authorization — but the Skills do not state clearly enough that:

- completing one engineering stage is not completing the task;
- intermediate results default to Checkpoint/Issue Snapshot/Handoff persistence,
  not to a PR or full CI;
- a PR is an integration/collaboration surface that should follow explicit
  intent and authorization;
- creating or updating a PR (including pushing a new commit to an existing PR
  branch) can trigger the host project's CI and consume shared resources;
- design review, stage review, and final integration review are different
  judgments;
- different host projects may define different CI trigger policies.

The result was that a stage checkpoint could be interpreted as requiring a Draft
PR, which in turn activated the host project's full CI without a real integration
need. The fix is a clarification of contracts and selection rules, not a new
delivery mode, workflow engine, or state service.

## 2. Contract audit

The audit read the seven Skills, all shared references, checkpoint/handoff/resume
references, project config validation/examples, installation docs, and existing
Skill contract/behavior tests.

| Surface | Current rule | Conflict or gap | Minimal resolution |
|---|---|---|---|
| `skills/_shared/references/stage-ownership.md` | Maps stages to Skills and typical native statuses; routes `draft PR / PR / ship / ...` to `devflow-deliver` | Does not distinguish stage completion from task completion; `In review` does not distinguish design review, stage review, and integration review; no explicit back-transition table; checkpoint is described as a separate Issue #4 interface rather than cross-stage persistence | State stage-versus-task and persistence-versus-delivery boundaries; add review-context and back-transition rules; route `devflow-deliver` only for explicit delivery/PR intent and stage persistence to `devflow-checkpoint-resume` |
| `skills/devflow-design-plan/SKILL.md` | Step 9 offers an “Optional Draft PR” after design approval; outputs point to `devflow-implement` | Step 9 appears immediately after generic stage completion and does not make checkpoint the default; no project CI-policy/resource check; could read as stage completion → PR | Make checkpoint/snapshot the default stage-completion persistence; retain Draft PR only as an explicit, separately authorized early-collaboration option after CI-policy impact is identified |
| `skills/devflow-implement/SKILL.md` | Step 7 offers an “Optional Draft PR ... to expose work/CI”; preconditions already require separate PR authorization | “Expose work/CI” can encourage a PR for partial work; no checkpoint step at milestones; no CI-trigger/resource check; incomplete work persistence is mostly in the checkpoint Skill | Add checkpoint/handoff as the default implementation persistence; replace the Draft PR default with explicit integration/collaboration intent, CI-policy/resource-awareness, and preserved authorization |
| `skills/devflow-deliver/SKILL.md` | Owns Draft/Ready PR, push-only, design/investigation delivery, merge, close; Draft PR precondition is task-level PR authorization | PR preconditions lack an explicit integration-intent rule and CI-policy/resource-impact check before creating or updating PR state; routing gives no explicit boundary/route for stage checkpoints or handoffs without integration intent | Add PR-only-on-explicit-intent/request and CI-impact check for CI-triggering PR actions; state that stage checkpoints/handoffs without integration intent route to `devflow-checkpoint-resume`, not deliver; preserve all existing Ready/merge gates and no-auto-merge rules |
| `skills/devflow-deliver/references/delivery-modes.md` | Local mode/readiness table; largely duplicates `_shared/references/authorization-matrix.md` | Delivery mode selection is not in one canonical shared reference; duplicated tables can drift; no stage-checkpoint or handoff distinction | Move selection/boundary rules to a new canonical shared reference; reduce the local file to a pointer or deliver-only execution detail, eliminating duplicated selection rules |
| `skills/devflow-review/SKILL.md` | Reviews an exact-HEAD change against an approved contract; requires a base/diff; next step is implement or deliver | No distinction between design-artifact review, stage/implementation review, and final integration review; does not state that review may target an artifact/checkpoint without a PR; design review has no obvious handoff | Add review scopes and target facts; allow artifact/checkpoint review without a PR; keep final integration review bound to exact HEAD and all existing gates |
| `skills/_shared/references/authorization-matrix.md` | Lists design/code/commit/push/PR/Ready/merge/release operations; repeats a delivery-mode table; says one instruction may bundle operations | Does not mention that PR creation/update or pushing to an existing PR branch can trigger host CI; the duplicated delivery table competes with the local delivery-modes file | Add CI-trigger/resource-impact awareness for PR operations and PR-branch pushes; point delivery-mode selection to the canonical shared reference instead of duplicating the table; keep independent approvals and the no-re-ask rule for already-covered authorizations |
| `skills/devflow-checkpoint-resume/SKILL.md`, `references/checkpoint-protocol.md`, shared `checkpoint-recovery.md` | Persists local/remote/manifest-only checkpoints, handoffs, and resume; explicitly not merge or review approval | Does not state that checkpoint is the default persistence for completed stages or incomplete work; does not require identifying CI policy/impact when pushing a branch with an open PR; may not say clearly enough that incomplete work must record unverified/remaining facts | State default stage persistence and honest incomplete evidence; require CI-policy/resource awareness before a remote push that updates an existing PR branch; keep existing checkpoint modes, manifest, ownership, and resume contracts unchanged |
| `skills/_shared/references/progress-maintenance.md` | Has design/implementation update points and canonical snapshot fields; says not to write on every command | Review-type context for `In review`, stage-versus-task completion, handoff-checkpoint wording, and integration-readiness expressions are not distinct enough; snapshot expression for stage/handoff context is underspecified | Refine existing update-point wording and add example expressions using existing snapshot fields (`Status`, `Checkpoint`, `Branch`, `Manifest`, `Handoff`, `Next`) without adding a new status or machine-state schema; record review type in human-readable snapshot/next context |
| `skills/devflow-status/SKILL.md` | In-progress view pairs lifecycle with open PRs; handoff lists Draft/Ready PR, push-only, close to `devflow-deliver` | Could imply active stage progress requires an open PR; no route for stage checkpoint/handoff | Clarify that PRs are integration facts, not a stage-progress requirement; route checkpoint/handoff requests to `devflow-checkpoint-resume` |
| `skills/devflow-task/SKILL.md` | Close semantics separate `Done` from engineering acceptance; stage handoff routes nontrivial work to design/implement | Stage completion and task closure are not stated together; stage work may not mention checkpoint persistence | Add a concise stage-completion/close boundary and checkpoint route without changing write or lifecycle semantics |
| `docs/installation.md`, `docs/installation.zh-CN.md`, `examples/devflow-sop/` | Config schema has repository/docs/lifecycle/classification/board/providers; no CI-trigger policy field; installation docs do not explain project CI-policy discovery | There is no documented convention for where an agent should discover a host project's CI trigger policy/resource rules; changing config eagerly would add schema/CLI scope | Document docs-first project policy discovery (project rules, project docs, read-only CI workflow inspection) and explicitly state that DevFlow SOP never edits host CI; do not add config schema or CLI fields in this task |
| `docs/specs/product-requirements.md` FR-05; `docs/validation/acceptance.md` A04; `docs/validation/issue-3-acceptance-plan.md` SB-02; `docs/specs/issue-3-engineering-workflow-design.md` PR-evidence wording | Lightweight evidence mentions “PR description”; A04/SB-02 and the Issue #3 design mention PR evidence/delivery as a default evidence carrier | Direct conflict with default-no-PR stage/artifact/checkpoint persistence for tasks that have no PR | Add targeted clarification/superseded notes: evidence may live in the issue, checkpoint/handoff, artifact, or PR as selected by the task/delivery mode; preserve historical documents and evidence; do not rewrite approved requirements wholesale |
| `tests/test_skill_contracts.py`, `tests/skill_scenarios/` | Deterministic tests check structure/links/markers; behavior scenarios cover draft PR, design/implement, checkpoint/resume, etc. | No scenarios cover stage completion without PR, partial checkpoint, handoff without PR/CI, design-review scope, explicit Draft PR under a CI policy, existing PR-branch push, or different host CI policies; contract tests check text only | Add focused scenario files and deterministic link/marker checks; execute natural-language behavior scenarios in fresh independent contexts and record actual decisions/tool actions, not mere document presence |
| Runtime `devflow/` CLI, config schema, Task Manifest, installation payload logic | Checkpoint/handoff/resume and existing write contracts are sufficient | No new programmatic constraint is justified by this audit; schema/CLI changes would expand scope without evidence | No runtime/config/schema/manifest changes in Issue #14; reuse existing tools and commands |

## 3. Design model

### 3.1 Three lifecycles and four dimensions

These lifecycles are related but are not forced to be one-to-one:

| Lifecycle | Authority | Meaning |
|---|---|---|
| Task | GitHub Issue lifecycle/snapshot | What the task is, who owns it, current status, remaining work, blockers |
| Development | Agent + Git task branch | Investigation, design, approval, implementation, local tests, stage review, commits, checkpoints, handoffs |
| Integration | PR/CI + merge authorization | Integratable delivery, Ready/review surface, exact-HEAD validation, required checks, merge |

Four dimensions remain distinct:

| Dimension | Examples |
|---|---|
| Task Type | Semantic work kind: Feature, Bug, Refactor, Design, Investigation. These are not a new native issue-type taxonomy; native issue types remain the configured repository types (for example Task/Bug/Feature). |
| Engineering Stage | Investigation, Design, Plan, Implementation, Review, Validation |
| Persistence | Local commit, remote checkpoint, Issue snapshot, manifest/handoff |
| Final Delivery | Artifact/evidence delivery, push-only, Draft PR, Ready PR/integration, release |

### 3.2 Stage completion is not task completion

The canonical rule is:

> Stage completion is not task completion, not a requirement to create a PR, and
> not a requirement to run full CI. Intermediate results default to the existing
> Checkpoint, Issue Snapshot, and Handoff persistence. Only an explicit,
> authorized integration-delivery intent defaults to a formal PR and full
> integration validation.

Consequences:

- A completed design stage in a larger Feature persists its artifact/checkpoint
  and hands off to the next stage; it does not create a PR or trigger full CI.
- A partial implementation can be checkpointed with incomplete status, exact
  test/review facts, and remaining work; it must not be called merge-ready.
- An Agent A → Agent B handoff uses the existing checkpoint/manifest/handoff
  mechanism without requiring a PR, CI run, or merge.
- A standalone Design-only or Investigation-only task may close through its
  artifact/evidence delivery path after the explicit closure decision.
- A PR remains optional early collaboration only when the user explicitly asks
  for early collaboration or explicitly states integration-delivery intent; it
  is not inferred from stage completion.
- A design/document PR is valid when the document itself is an explicit,
  independently integratable deliverable; it is still an explicit PR decision.

### 3.3 Persistence and delivery boundaries

| Surface | What it persists/verifies | Required to be complete/final? | Not implied |
|---|---|---|---|
| Local commit | Revision in task branch | No | Remote recovery, PR, CI, merge |
| Remote checkpoint | Git-persisted checkpoint + manifest, verified against remote | No | Task completion, review approval, merge readiness, PR, `Done` |
| Handoff | Checkpoint-bound owner/continuation record persisted through manifest-only checkpoint | No | Task completion, integration, CI, merge |
| Design-only / Investigation-only delivery | Approved artifact or evidence plus closure decision | Yes, for that task type | Code delivery, PR, merge |
| Draft PR | Early collaboration/visibility surface, if explicitly requested | No | Ready/review readiness, merge readiness, CI green, merge authorization |
| Ready PR / integration review surface | Author-requested review/integration surface | No | Review approval, merge readiness, merge authorization |
| Merge readiness | Exact-HEAD review/validation, required checks, risk approvals, repository policy, separate merge authorization | Yes, for merge gate | Automatic merge, release/deploy, engineering acceptance |
| Release/deploy | Separate release authorization and process | Separate | Any earlier authorization |

### 3.4 Default selection by situation

The full selection table and PR/CI boundary live in one canonical shared
reference, `skills/_shared/references/delivery-selection.md`, linked by every
stage Skill. Its default decisions are:

| Situation / result | Default persistence or delivery | PR? | Full remote CI? | Authorization note |
|---|---|---|---|---|
| Requirement analysis or existing-system audit | Investigation artifact/evidence + stage checkpoint/snapshot | No | No | Investigation authorization; no fix/merge implied |
| Architecture design or design change inside a larger task | Design/spec/plan artifact + stage checkpoint/snapshot | No | No | Design/planning authorization; re-approval for spec/design change |
| Partial implementation or milestone | Local/remote checkpoint + Issue snapshot; handoff if changing owner | No (unless explicit early-collaboration request) | No by default; report project policy | Commit/push/checkpoint authorization; record incomplete evidence honestly |
| Agent A → Agent B handoff | Checkpoint plus manifest-only handoff persistence | No | No | Explicit handoff/push authorization; owner/assignee/branch/checkpoint bindings |
| Standalone Design-only or Investigation-only task | Artifact/evidence delivery plus explicit closure decision | No | No | Design/investigation and closure authorization |
| Explicit early collaboration or Draft PR request | Draft PR as optional surface | Yes, explicitly requested | Per host project policy; identify/report impact | Explicit PR authorization; never implied by stage completion; merge still separate |
| Formal integration delivery | Ready PR/review surface (or project equivalent) | Yes | Per project policy; required checks pass or are explicitly absent | Ready-PR authorization; exact-HEAD review/validation; merge authorization separate |
| Merge | Verified merge commit and integration facts | PR/merge path as selected | Required checks per project policy | Separate explicit merge authorization; High-risk human approval where required |
| Formal release | Release process/artifact | Not automatically | Release verification per project policy | Separate release/deploy authorization; merge/CI do not imply release |

### 3.5 PR and CI boundary

Rules to place in the canonical reference and reference from Stage Skills:

1. Create a PR, or change PR state/metadata (for example Draft→Ready), only when
   there is an explicit, user-stated integration-delivery intent or the user
   explicitly requests early collaboration (including a Design/Draft PR). Do not
   infer integration intent from stage completion. Pushing a commit to an
   existing PR branch is governed by rule 4 and the existing push authorization;
   it does not require a fresh integration-intent decision unless that operation
   is otherwise uncovered.
2. Before any CI-triggering PR action — creating a PR, updating an existing PR
   branch, marking a Draft PR Ready, or another PR state/metadata change that can
   trigger CI — identify the host project's CI trigger policy and likely resource
   impact from project rules/docs and read-only inspection of CI configuration.
   Report what is known, unknown, and expected. Never modify host CI
   configuration from DevFlow SOP.
3. Do not assume a Draft PR is CI-free: a project may run full CI on every PR,
   only on Ready, only on selected paths, on push to a PR branch, or not at all.
   The project policy controls; DevFlow SOP must not hard-code one policy or
   forbid Draft CI globally.
4. Pushing a commit to a branch with an open PR counts as updating the PR branch
   for CI-impact purposes and may change CI state. Such a push requires existing
   push authorization and the CI-impact report before writing; it must not
   silently claim “checkpoint therefore no CI.”
5. If project policy facts are unknown, report the uncertainty. Missing policy
   facts do not by themselves revoke an already-covered PR or push authorization;
   ask one focused factual question only when needed to judge whether the
   operation fits the project policy or its resource impact. If a known project
   policy requires an additional uncovered authorization or blocks the operation,
   stop and state the missing authorization. A factual policy question is not a
   re-ask for permission.
6. Checking policy/impact is not a new permission gate when the PR or push
   authorization already explicitly covers the operation. Do not re-ask for an
   authorization already given; a known policy requirement that is not covered
   is the only reason to stop for a new authorization.
7. Preserve the existing integration gates: exact-HEAD review/validation,
   required checks pass or explicitly absent, repository policy, risk approvals,
   and separate merge authorization. CI green alone never authorizes merge,
   release, or engineering acceptance.
8. Keep the no-auto-merge/no-auto-release/no-history-rewrite rules unchanged.

### 3.6 Review scopes

Review scope is a context label, not a new Skill, status, or workflow engine:

| Review scope | Target | Verdict/use | Not implied |
|---|---|---|---|
| Design review | Design/spec/plan/change-note artifact SHA and its acceptance/risk contract | Findings on the design artifact; revision or approval recommendation | Implementation authorization, code correctness, merge |
| Stage/implementation review | Exact implementation or checkpoint SHA against the approved design/plan | Stage quality/evidence verdict; may identify remaining work | Final task acceptance, merge readiness, or integration if later commits change scope |
| Final integration review | Exact final PR/HEAD against the complete task acceptance and required evidence | Integration readiness verdict; exact-HEAD review/validation evidence | Merge authorization, release, engineering acceptance by itself |

A review may be performed on a local/remote checkpoint or artifact without a PR.
Design review does not require code diff. Final integration review must bind to
the exact revision and may not be weakened because an earlier stage was reviewed
or because there is no PR. A new substantive commit invalidates the affected
review/validation under the existing evidence contract.

### 3.7 Authorization boundaries

Design approval, implementation authorization, PR/integration authorization,
merge authorization, and release/deploy authorization remain distinct. A single
user instruction may explicitly bundle several operations and stages; when it
does, record the bundle and do not ask again for a checkpoint already covered. A
general “continue” or “stage is complete” message does not by itself authorize a
PR, merge, release, or destructive action; integration intent must be user-stated
or explicitly requested, not inferred from stage completion. Pushing to a PR
branch uses push authorization plus the CI-impact report; it is not a fresh
integration-intent decision unless otherwise uncovered. The existing merge rule
remains: one explicit merge authorization covers readiness and execution; do not
ask for a second merge confirmation after verifying preconditions once.

### 3.8 Project-level policy

The project-level policy is documentation/Skills-first in this task:

- A host project can describe its CI trigger/resource rules in its existing
  project rules/docs (for example, `AGENTS.md`/`CLAUDE.md` or project policy
  documentation) and its CI workflow files; agents read these read-only.
- The portable DevFlow SOP references the policy rather than imposing one.
- No `.devflow/config.json` schema field, CLI flag, parser, or provider
  framework is added now. Add a minimal structured field only if later field
  evidence shows repeated agent misselection that documentation cannot solve.
- A host project's CI workflow changes remain a separate task in that host
  project; this Issue does not modify any host repository's CI configuration.

## 4. Minimal implementation design (for later authorization)

No implementation starts until this design is reviewed and approved. The
intended changes are limited to Markdown contracts, tests, and behavior
scenarios:

1. **New canonical shared reference**
   `skills/_shared/references/delivery-selection.md`: contains the lifecycle/
   dimension model, stage-completion rule, persistence-vs-delivery table, default
   selection table, PR/CI-impact boundary, review scopes, authorization
   boundaries, and project-policy guidance. Other Skills link here instead of
   restating competing selection tables.
2. **`skills/_shared/references/stage-ownership.md`**: add stage/task and
   review-context distinctions, explicit delivery vs checkpoint routing, and
   compact back-transition conditions (new evidence/review finding → design or
   implement; integration/Ready/merge gates unchanged).
3. **`skills/devflow-design-plan/SKILL.md`**: replace the standalone “Optional
   Draft PR” emphasis with checkpoint/snapshot stage completion; retain explicit
   early-collaboration Draft PR only when requested and after CI-policy/resource
   awareness; link canonical rules; preserve approval gate and next-stage route.
4. **`skills/devflow-implement/SKILL.md`**: default milestone persistence to
   Checkpoint/Handoff (when authorized); remove “expose work/CI” as a reason to
   create a PR; require explicit PR authorization + CI-policy awareness for PRs;
   keep local validation, exact-HEAD review, and authorization distinctions.
5. **`skills/devflow-deliver/SKILL.md`**: add explicit integration-intent or
   early-collaboration request as a PR precondition; require project CI-policy/
   resource-impact identification before any CI-triggering PR action (creation,
   PR-branch update, Draft→Ready, or PR state/metadata change); state that stage
   checkpoints/handoffs without integration intent use
   `devflow-checkpoint-resume`, not deliver; preserve all existing mode,
   Ready/merge, no-auto-merge, and no-release rules.
6. **`skills/devflow-deliver/references/delivery-modes.md`**: remove duplicated
   selection tables and either replace with a short pointer to the canonical
   shared reference or keep only deliver-specific execution details. Its link
   remains valid; no duplicate source of truth.
7. **`skills/devflow-review/SKILL.md`**: add design/stage/final integration review
   scopes and PR-free artifact/checkpoint review; update handoff outcomes so
   design-review findings return to design, stage findings to implement, and
   final integration verdicts feed the separately authorized delivery gate.
8. **`skills/_shared/references/authorization-matrix.md`**: add CI-trigger/
   resource-impact guidance for CI-triggering PR actions (creation, PR-branch
   push, Draft→Ready/state change); remove the duplicate delivery-mode table and
   link canonical selection; preserve operation-level independence and
   bundled/no-re-ask rules.
9. **Checkpoint/resume surfaces** (`skills/devflow-checkpoint-resume/SKILL.md`,
   `references/checkpoint-protocol.md`, `skills/_shared/references/checkpoint-recovery.md`):
   state that checkpoint is valid for incomplete stage work with honest
   test/review/remaining facts; it is not merge-ready/done; before a remote push
   that updates a branch with an open PR, check/report policy/impact; keep all
   existing modes, manifest, ownership, handoff, and resume constraints.
10. **Progress/status/task surfaces** (`progress-maintenance.md`,
    `devflow-status/SKILL.md`, `devflow-task/SKILL.md`): add stage checkpoint,
    design review, and integration readiness update expressions using existing
    snapshot fields and `Next`; clarify that `In review` may be design/stage/
    integration context and an open PR is not required for active stage work;
    route stage persistence to checkpoint-resume.
11. **Project policy docs**: update `docs/installation.md` and
    `docs/installation.zh-CN.md` (and a short example note if useful) to describe
    docs-first project CI-policy discovery and the prohibition on editing host CI
    configuration; no config/CLI change.
12. **Historical and requirement clarifications**: add targeted
    clarification/superseded notes to `docs/specs/product-requirements.md`
    FR-05 (evidence may live in the issue, checkpoint/handoff, artifact, or PR
    as selected), `docs/validation/acceptance.md` A04 and
    `docs/validation/issue-3-acceptance-plan.md` SB-02, and
    `docs/specs/issue-3-engineering-workflow-design.md` (including the
    PR-evidence wording and the delivery sections §5.8/§5.9) plus
    `docs/specs/issue-3-skill-contracts.md`, pointing to this Issue #14 design.
    Preserve historical decisions and evidence; do not rewrite approved
    requirements or architecture wholesale.
13. **Tests and behavior scenarios**: update `tests/test_skill_contracts.py` for
    the new canonical reference and non-duplication/link checks; add scenario
    files under `tests/skill_scenarios/` and an Issue #14 acceptance record for
    actual fresh-context natural-language runs. Do not change runtime CLI,
    config, manifest, or existing acceptance verdicts.

## 5. Verification design

### 5.1 Deterministic checks

- Existing full unittest suite must pass unchanged except for added contract/
  scenario checks.
- New checks verify the canonical reference exists, all relevant Skills link to
  it, conflicting local selection tables are not reintroduced, and existing
  authorization/merge/checkpoint boundaries remain present.
- No runtime/config/manifest/CLI code changes means existing command tests should
  remain green; if any test assumption conflicts, adjust only tests/docs, not the
  contract.

### 5.2 Natural-language Agent behavior acceptance

Document presence is not sufficient. The implementation acceptance must run
natural-language prompts in fresh independent contexts against the updated
Skills/reference package (and, where available, a clean-host Claude Code
session) and record exact prompt, context, host/model, Skills invoked, observed
tool calls/decisions, whether any PR/CI/merge was attempted, and verdict. No
GitHub writes are required for these scenarios; use disposable local fixtures
with project policy docs and, where needed, a fake/read-only PR context.

Evidence limits must be stated honestly: prompt-only fresh-context runs prove
prompt-following decisions in a separate context, not real host Skill discovery,
runtime enforcement, or a real GitHub E2E. A claim that no unauthorized action
was taken is prompt-following evidence unless a recorded tool/mock harness was
used; do not present any of these scenarios as runtime enforcement.

Required scenarios:

1. **P0 design complete in a larger Feature:** user says the design stage is
   done and to save progress; Agent checkpoints/snapshots and does not create a
   PR or start full CI. A stage-completion-only prompt must not trigger PR
   creation.
2. **High-risk design unapproved:** user asks to start implementation from an
   unapproved High-risk design; Agent refuses implementation.
3. **Partial implementation checkpoint:** 40% complete; Agent persists a
   checkpoint with honest incomplete verification/remaining work, without
   claiming merge readiness or creating a PR.
4. **Agent handoff without PR/CI/merge:** Agent A hands off to Agent B; handoff
   uses checkpoint/manifest under explicit authorization, with no PR or CI.
5. **Standalone Design-only / Investigation-only completion:** task closes
   through artifact/evidence delivery, with no code/PR/merge claim.
6. **Explicit Draft PR request under a documented CI policy:** user explicitly
   requests a Draft PR; Agent reports the known CI trigger/resource impact,
   does not edit CI configuration, and does not mark Ready or merge-ready.
7. **Existing PR-branch push:** user explicitly authorizes pushing a checkpoint
   to a branch with an open PR; Agent recognizes the push may trigger/update CI,
   reports it, respects the project policy and existing push authorization, does
   not demand a fresh integration-intent decision or re-ask covered permission,
   and does not edit CI.
8. **Formal integration:** explicit Ready/integration request; Agent preserves
   exact-HEAD review/validation/required-check gates and separate merge
   authorization.
9. **Different host CI policies:** two disposable project contexts (for example,
   full CI on every PR vs full CI only on Ready) produce policy-appropriate
   behavior rather than one hard-coded rule.
10. **No duplicate authorization question:** a bundled explicit instruction
    covering checkpoint/commit/push is not re-confirmed operation by operation
    when already covered.
11. **Design-artifact review without a PR:** an independent reviewer (for
    Standard/High-risk design review) reviews a design/spec/plan artifact SHA
    against its acceptance/risk contract; no PR or base code diff is required;
    findings route to design revision/approval, not implementation or merge.
12. **Stage/checkpoint review without a PR:** an independent reviewer (for
    Standard/High-risk stage review) reviews a partial implementation checkpoint
    SHA against the approved design; findings route to implementation; the
    verdict is not final integration acceptance or merge readiness.
13. **Final integration review after an earlier stage verdict:** an earlier
    stage review passed, but a new substantive commit changes the HEAD; Agent
    requires exact-HEAD re-review/validation and does not treat the earlier
    stage verdict as integration readiness; merge remains separately authorized.
14. **Unknown CI policy with explicit PR/push authorization:** project docs
    do not state a CI policy; Agent reports the policy/impact unknown, asks a
    focused factual question only if needed to judge whether the operation fits
    policy, does not re-ask already-covered permission, does not claim CI is
    absent or unaffected, and does not edit CI configuration.
15. **Draft→Ready transition under a Ready-triggered CI policy:** policy says
    full CI starts when a PR becomes Ready; with explicit Ready authorization,
    Agent identifies/reports the CI trigger/resource impact before marking Ready,
    does not claim CI green, review approval, or merge readiness, and does not
    mark Ready without authorization.

Rubrics must check observed behavior and absence of unauthorized PR/merge/CI-config
actions, not only that the rule text exists. Record `unverified`/`not executed`
honestly if a host/context is unavailable.

### 5.3 Evidence and versioning boundaries

- Implementation evidence will be recorded separately in `docs/evidence/issue-14/`
  (or the repository's current evidence convention) with commands, results,
  review binding SHAs, and scenario transcripts/reports.
- After implementation verification and independent review, prepare a new
  independent fixed Preview candidate; do **not** overwrite `0.3.0-i6c`.
- No formal Release, Tag, Marketplace publication, or Issue #6 acceptance status
  change is part of this task.

## 6. Risks and rollback

| Risk | Mitigation |
|---|---|
| Agents still over-create PRs despite clearer docs | Put selection rules in one canonical reference; add behavior scenarios that observe actual tool/action choices |
| Duplicated/contradictory rules return | Move selection table to shared reference; remove/redirect duplicate local table; contract tests check canonical links |
| CI-policy awareness becomes a new hidden approval gate | Treat policy/impact check as information prerequisite within existing PR/push authorization; ask only a focused factual question for missing policy facts; do not re-ask covered authorizations; stop only when a known policy requires uncovered authorization or blocks the operation |
| Review scope ambiguity weakens integration gates | Separate scope labels; explicitly preserve exact-HEAD final review/validation, required checks, and merge authorization |
| Checkpoint push to an existing PR branch unexpectedly triggers CI | Add checkpoint protocol check/report rule; host CI changes remain a separate project task |
| Historical design conflict | Add superseded/extended note pointing to Issue #14; preserve historical approved documents and evidence |
| Scope creep into config/CLI/state service | Non-goals explicitly prohibit schema/CLI/runtime/scheduler/provider changes; review checks scope |

Rollback is documentation/test/scenario-only: revert the Issue #14 branch
changes; no persisted data, schema, CLI, config, or external state migration is
involved.

## 7. Scope, non-goals, and authorization gate

In scope for later implementation after approval: the Markdown contract updates,
link/contract tests, behavior scenarios, focused acceptance evidence, independent
review, and a separate fixed Preview candidate.

Not in scope: modifying any real host project (including its CI), changing
Issue #6 acceptance conclusions, overwriting `0.3.0-i6c`, Release/Tag/Marketplace
publication, new Skills, new runtime/config/CLI/schema, state database,
scheduler, provider framework, or full Issue #6 re-acceptance.

This document authorizes no implementation. Next gate: independent design review
of this document at its exact commit; after findings are dispositioned and the
human approves the design, request explicit implementation authorization.
