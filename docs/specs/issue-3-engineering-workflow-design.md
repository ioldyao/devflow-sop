# Issue #3 — native engineering workflow and Skill contracts

Status: **DRAFT for independent review**. This is a detailed design proposal,
not an approved design and not an implementation authorization.

- Repository: `ioldyao/devflow-sop`
- Base: `main` at `f29adf55113c54af242261fe222c01242d03796b`
- Issue: [#3](https://github.com/ioldyao/devflow-sop/issues/3)
- Supersedes: none. It extends the approved v0.2 requirements, architecture,
  acceptance contract, and Issue #2 implementation.
- Implementation: **not started**. No core Skill is implemented by this
  document.

## 1. Problem and outcome

Issue #2 proved a GitHub-native tracker and a safe lifecycle writer. It did not
define how a feature, bug, refactor, design-only task, review, validation, or
delivery actually runs. Without that contract, an agent can:

- apply a full PRD to a one-line change, or skip design on a High-risk change;
- write a plan that is not connected to a durable spec;
- claim completion from tests it never ran;
- self-review and call it independent;
- treat a tracker `Done`, a merged PR, or green CI as engineering acceptance;
- silently drift from the approved design;
- let an installed third-party skill hijack a stage;
- load every historical document at startup and lose the task in context rot.

The outcome of Issue #3 is a **small, native, risk-scaled engineering workflow**
with explicit stage contracts and Agent Skills, usable with no third-party
skill pack, while preserving the existing GitHub-native state, authorization,
evidence, and recovery contracts.

## 2. Scope and non-goals

### In scope

1. Risk classification and process scaling.
2. Feature, bug, refactor, design/planning, TDD/verification-first,
   implementation, independent review, validation, and delivery stages.
3. Spec-anchored engineering and incremental specification.
4. Minimal native Skill contracts and stage routing.
5. Context-engineering rules.
6. Independent review and evidence rules.
7. Third-party Skill coexistence and trigger boundaries.
8. Interfaces to Issues #2, #4, #5, and #6.
9. A minimal vertical-slice implementation plan and acceptance approach.

### Out of scope

- Implementing the core Skills in this issue.
- Reimplementing issue status, transport, permission, or task-management tools.
- Checkpoint mechanics, Task Manifest schema, handoff/resume implementation
  (Issue #4).
- Installation, upgrade, uninstall, host adapters (Issue #5).
- Real board verification, host compatibility, plugin coexistence evidence,
  and full end-to-end acceptance (Issue #6).
- Third-party provider adapters or a Provider framework.
- Automatic merge, release, deployment, or a resident controller.
- Custom issue statuses or a second lifecycle system.
- Full A01–A28 acceptance. This design defines how later work will be tested;
  it does not change any scenario status.

## 3. Baseline constraints

The design inherits these approved constraints:

- GitHub issue status is the lifecycle authority. `Backlog`, `Todo`,
  `In progress`, `In review`, `Done`, `Not planned`, and `Duplicate` are fixed.
- Type, risk, dependencies, sub-issues, milestones, PRs, checks, and merge facts
  are read from GitHub. The Issue body is a human snapshot, not a machine state
  store.
- Design, plans, specs, and evidence live in Git; the Task Manifest (Issue #4)
  is the only structured recovery metadata.
- The core Skills use only portable Agent Skills frontmatter:
  `name`, `description`, `license`, `compatibility`, `metadata`, and
  experimental `allowed-tools`. Host-specific fields belong to adapters.
- At most one primary workflow runs per stage.
- A single execution owner writes code for one task at a time.
- Merge, release, deploy, and destructive environment operations each require
  separate explicit authorization. Merge is never included in task-level
  authorization.
- No automatic merge, no automatic release, no hidden local state store.

### 3.1 Issue #3 entry facts

Read live through the existing deterministic tools on 2026-12-13:

- Issue #3 is open, lifecycle `Backlog`, and unassigned.
- Native type and risk are unset (`unknown`); labels and milestone are absent.
- Dependencies and sub-issues are known empty.
- The Issue Contract structure is present; the tool does not make the semantic
  readiness verdict.
- One closed related issue (#1, architecture approval) appears in duplicate
  search, not a duplicate candidate.

This design does not change Issue #3's classification. The implementation
phase must classify it explicitly before writing production Skill files.

## 4. Risk model and process scaling

Risk is a **routing decision**, not a label applied once and forgotten. The
Skill records the evidence for the classification; a deterministic trigger
scan may later supply inputs, but the final classification is semantic.

### 4.1 Risk levels

| Level | Definition | Default obligations |
|---|---|---|
| **Lightweight** | Documentation/test-only, or a few-line change with no wire format, schema, persisted state, data-loss path, isolation boundary, security surface, dependency, CI/release change, or public contract change. | Change note in the issue/PR; targeted verification; self-review. No design document or plan file. |
| **Standard** | Normal code change, feature, bug fix, refactor, test-infrastructure change, or contract-adjacent documentation. | Concise spec/plan when nontrivial; TDD or verification-first; independent review; exact-HEAD validation; PR evidence. |
| **High-risk** | Authentication/authorization, secrets, permissions, persisted data or migrations, public API/CLI/wire contracts, destructive operations, dependency/supply-chain, CI/CD/release, concurrency/ownership, cross-repository work, security-sensitive behavior, or broad architecture used by other tasks. | Approved design, rollback plan, independent review (human/security where applicable), full validation, and explicit human merge approval. |

Rules:

- If unsure between Lightweight and Standard, choose **Standard**.
- Any High-risk trigger makes the task High-risk regardless of diff size.
- Unknown risk is treated as Standard until classified.
- A risk label/field is a tracker fact; it does not replace the semantic
  classification recorded in the design/plan/PR.
- Risk can be influenced by the environment: a docs-only change to a
  security-sensitive contract is not automatically Lightweight.

### 4.2 Activity matrix

| Activity | Lightweight | Standard | High-risk |
|---|---|---|---|
| Intake / readiness | Required | Required | Required |
| Risk classification | Required | Required | Required |
| Spec decision | Change note or none | Concise spec/plan when nontrivial; change note otherwise | Approved design + spec/contract; rollback plan; threat/security notes |
| Plan | Inline checklist | Plan file with tasks, tests, and validation | Plan + verification strategy + rollback + independent review plan |
| TDD / verification-first | Targeted check; test-first when behavior changes | Failing test/regression first; full affected suite | Reproduction + negative/security tests + rollback verification |
| Implementation | Required | Required | Required |
| Self-review | Required | Required | Required |
| Independent review | Not required | Required | Required; human/security reviewer where applicable |
| Validation | Targeted evidence | Full applicable acceptance evidence | Full acceptance + negative/security/rollback evidence |
| Delivery / PR | PR description carries problem, fix, evidence | PR + checks + exact-HEAD review | PR + explicit human merge approval + verified rollback |
| Merge authorization | Separate | Separate | Separate + human approval |
| Spec-drift check | Change-note consistency | Spec/plan consistency | Approved amendment; re-review if contract changes |

### 4.3 Escalation and de-escalation

Escalate immediately when any of these appears:

- the change touches auth, secrets, permissions, persisted data, migrations,
  public contracts, dependencies, CI/release, concurrency/ownership, or
  cross-repository behavior;
- implementation needs a new abstraction, module boundary, or data shape not in
  the approved design;
- the scope grows beyond one coherent workstream;
- a test reveals behavior that the spec/change note does not describe;
- the plan cannot be executed without an unresolved product or architecture
  decision;
- a destructive or externally visible operation becomes necessary.

On escalation:

1. Stop the current stage.
2. Record the trigger and the observed evidence.
3. Reclassify with the required authority (the tracker write is explicit, not
   automatic).
4. Invalidate the affected design, plan, review, and validation evidence.
5. Re-enter the appropriate stage; do not continue on the old approval.

De-escalation is allowed only by explicit human decision, with a recorded
reason and a check that no High-risk trigger remains. It invalidates evidence
that was produced under the higher-risk process only if the evidence contract
changes.

### 4.4 Review and approval gates

| Risk | Design approval | Independent review | Merge |
|---|---|---|---|
| Lightweight | Not required; change note is the contract | Self-review | Separate explicit authorization |
| Standard | Plan/spec review before implementation when nontrivial | Required, exact HEAD | Separate explicit authorization |
| High-risk | Required before implementation | Required; human/security review where applicable | Separate explicit human authorization; rollback verified |

A design approval is not a merge approval. A plan approval is not a merge
approval. A tracker `Done` is not engineering acceptance.

## 5. Native engineering workflow

The workflow is a set of **stage contracts**, not a resident state machine.
Native status reflects the broad phase; versioned documents and the Issue
snapshot carry the detail.

### 5.1 Stage contract table

| Stage | Native status (typical) | Inputs | Outputs | Done | Failure / backtrack | Authorization boundary |
|---|---|---|---|---|---|---|
| **Intake** | `Backlog` → `Todo` | Issue, project rules, config, live status, dependency facts | Readiness verdict, type/risk, spec decision, recommended stage | Contract is ready, risk is classified, no blocker | `NEEDS_CONTRACT_WORK`, `BLOCKED`, or `NO_ACTION`; stop | Audit is read-only; tracker writes need explicit authorization |
| **Design / spec / plan** | `In progress` | Issue, code evidence, existing specs, risk | Spec/design/plan/change note, acceptance, verification strategy, rollback (High-risk) | Required artifacts approved at a revision | Unresolved decision, missing evidence, risk escalation; return to intake or revise | Design artifacts only; no implementation; no merge |
| **Implement** | `In progress` | Approved plan/spec or change note, code, test commands | Code, tests, commits, implementation evidence, deviations | All plan tasks complete; RED/GREEN and affected checks pass | Plan/spec conflict, missing primitive, risk escalation, repeated failed fix; return to design | Code/tests/commit within task authorization; no merge/release |
| **Review** | `In review` | Exact HEAD, spec/plan, diff, tests, issue contract | Review report, findings and terminal dispositions, verdict | Every finding has a disposition; review bound to exact HEAD | No independent context → pending review; new commit invalidates; return to implement | Review only; reviewer does not author the fix; no merge |
| **Validate** | `In review` | Exact HEAD, acceptance criteria, commands, environment | Command/output/exit evidence; unexecuted/failed list | Applicable acceptance evidence exists and is bound to SHA | Missing capability or failed check → report; return to implement/design | Run only authorized, trusted commands; no false pass |
| **Deliver** | `In review` → `Done` | Approved review/validation, PR, merge authorization | PR, check facts, merge commit, issue close | Merge separately authorized and verified; issue state is correct | Checks/review stale, authorization missing, merge conflict; stop | Create PR under task authorization; merge/release/deploy separate |
| **Pause / handoff** | Current status unchanged | Issue snapshot, docs/SHAs, evidence, remaining work | Recoverable snapshot and next action; Task Manifest input for #4 | A fresh reader can reconstruct state | Missing recovery context → not a valid handoff | No write beyond authorized snapshot/checkpoint |

### 5.2 Feature development

1. Intake: verify contract, dependencies, risk, and spec decision.
2. Design/spec/plan according to risk. Lightweight may use a change note only.
3. Implement in small tasks using TDD or verification-first.
4. Self-review, then independent review for Standard/High-risk.
5. Validate against acceptance criteria at the exact HEAD.
6. Create PR only with authorization; merge only with separate authorization.
7. Close the issue only after the merge fact and accepted state are verified.

Lightweight features still need a written problem/fix/evidence description,
even if it lives in the PR rather than a design document.

### 5.3 Bug diagnosis and fix

1. Intake: capture symptom, expected behavior, reproduction, affected contract.
2. Reproduce consistently; if impossible, record the evidence gap and stop
   before designing a speculative fix.
3. Find the root cause. Do not patch a symptom to make a test pass.
4. Write the failing regression test (RED), then the minimal fix (GREEN).
5. Check whether the bug exposes a spec gap; update the change note/spec if the
   intended behavior was unclear or wrong.
6. Review and validate the exact HEAD.
7. Deliver with the reproduction, root cause, regression proof, and evidence.

A bug fix is not automatically Lightweight. A one-line auth or data-loss fix is
High-risk.

### 5.4 Refactoring

1. Characterize current behavior with tests or observable checks.
2. State the behavior that must not change and the structural outcome.
3. Refactor in small steps, keeping the behavior tests green.
4. If public behavior or architecture changes, treat it as a feature/design
   change, not a pure refactor.
5. Review for unnecessary abstraction, scope creep, and dead code.
6. Validate behavior and, where applicable, performance/resource constraints.

Pure internal refactors may use a change note instead of a full spec when the
behavioral contract is unchanged.

### 5.5 Design-only and planning-only tasks

A design-only request authorizes research and design artifacts, not code. The
Skill must stop after the design/plan is presented and approved. The next
implementation requires a new request. Planning and implementation are separate
authorization boundaries even in one conversation.

### 5.6 TDD and verification-first

- Default to RED → GREEN → REFACTOR for behavior changes.
- Watch the test fail for the expected reason before writing the fix.
- A regression test must fail before the fix and pass after it.
- For documentation, configuration, generated code, or a throwaway spike, TDD
  may be inappropriate; require explicit human agreement and still record the
  verification performed.
- A test that passes before the implementation exists is a finding about the
  test, not proof.
- Never delete or weaken a test merely to make a completion claim.

### 5.7 Engineering acceptance vs tracker facts

These are separate facts:

| Fact | Meaning | Not equivalent to |
|---|---|---|
| Issue `Done` | Native lifecycle state | Engineering acceptance |
| PR ready | Review process state | Review approval |
| CI green | Checks passed on a revision | Behavioral compliance |
| PR merged | Integration fact | Release, deployment, or acceptance |
| Review approved | Reviewer judgment on a revision | Validation evidence |
| Validation passed | Evidence bound to a SHA | Full task acceptance |
| Engineering acceptance | Review + validation + required checks + authorized closure | Any single native event |

The workflow reports these separately. It does not infer acceptance from a
tracker status, CI result, or merge alone.

### 5.8 Delivery authorization

- Task-level authorization may cover issue maintenance, code changes, targeted
  tests, staged commit/push, and PR creation.
- Merge always needs a separate, explicit authorization, at every risk level.
- High-risk merges additionally require human approval.
- Release, deploy, and destructive environment operations are separate again.
- The delivery Skill must stop before merge and state exactly what is missing.
- If a merge queue or branch rule changes the final commit, verify the merge
  commit separately from the PR HEAD.

## 6. Spec-anchored and incremental specification

### 6.1 Artifact roles

| Artifact | Purpose | Authority | Lifetime |
|---|---|---|---|
| **Spec** | Observable behavior contract: what must be true, inputs/outputs, errors, constraints, acceptance scenarios | Current behavior contract at a Git revision | Durable; updated by approved changes |
| **Design** | Technical approach, boundaries, decisions, data flow, risks, rollback | Approved design for one change | Durable for the change; may be superseded |
| **Plan** | Ordered implementation tasks, files, tests, verification, review focus | Execution plan derived from spec/design | Temporary; updated as work proceeds |
| **Change note** | Lightweight problem/fix/evidence/behavior delta | PR or issue record | Temporary; becomes history after delivery |
| **Evidence** | Command output, test results, review report, checks, merge facts | Bound to an exact revision | Historical; not a live status |

### 6.2 When a new spec is required

Create a new spec when at least one is true:

- a new capability or public behavior is introduced;
- a public API, CLI, wire format, permission, or persisted data contract
  changes;
- the work is High-risk;
- acceptance cannot be expressed by a short change note;
- multiple sessions or independent reviewers need a durable contract;
- a design decision must outlive the task.

### 6.3 Reuse, update, or change note

| Situation | Action |
|---|---|
| Existing spec covers the same capability and the behavior changes | Update the current spec (or write a delta if the project uses spec deltas). |
| Existing spec covers the capability and behavior is unchanged | Reference it; add a change note for the implementation. |
| New capability with a durable contract | Create a new spec at the project's chosen path. |
| Small local fix, docs/test-only, no durable behavior change | Change note in the issue/PR; no new spec. |
| Pure internal refactor with unchanged behavior | Change note; existing tests/spec remain the contract. |
| Implementation reveals the spec is wrong | Stop; amend the spec/design with approval; re-review. Do not silently code around it. |

A project may keep `docs/specs/`, `docs/plans/`, `docs/superpowers/`,
`openspec/`, or another structure. The workflow **discovers** existing
structures and does not force migration. The config `docs.root` is a default for
new task documents, not a mandatory layout.

### 6.4 Spec deltas without a framework

A project that already uses OpenSpec-style changes may keep doing so. For a
project that does not, a lightweight change note may use these optional
headings:

```markdown
## Behavior change
### Added
### Modified
### Removed

## Why
## Acceptance
## Verification
```

This is an **optional documentation convention**, not a new parser, schema, or
runtime. No Delta Spec framework is introduced in this issue.

### 6.5 Plan vs spec

- The spec says **what** must be observably true.
- The design says **how** the change is structured.
- The plan says **in what order** the work is done and how each step is
  verified.
- A plan may change without changing the spec. A spec change requires explicit
  approval and invalidates review/validation that depended on the old contract.
- Do not use the plan as the product contract, or the spec as an implementation
  checklist.

### 6.6 Deviations

When implementation must differ from the approved design/plan:

1. Stop and describe the conflict.
2. Decide whether it is plan-only or spec/design-level.
3. Plan-only: record the deviation and rationale; continue if within scope.
4. Spec/design-level: obtain approval for the amendment; update the artifact;
   re-review and revalidate the exact HEAD.
5. Never silently update the spec to match the code after the fact.

### 6.7 Current vs historical

- The current spec/design is authoritative at the current revision.
- Superseded designs are marked `SUPERSEDED`, with the replacement link and
  reason. They are preserved, not rewritten.
- Historical evidence keeps its original SHA and result.
- A new commit does not erase prior evidence; it makes it historical and
  potentially stale for the new revision.

### 6.8 Spec-drift check

Run at review and delivery:

1. Identify the changed observable behavior.
2. Locate the current spec/change note or state that none applies.
3. Map every acceptance scenario to a test, check, or explicit manual
   observation.
4. If code and contract differ, choose: fix the code, amend the spec with
   approval, or record an accepted deviation.
5. For High-risk, require an explicit approval record for a spec amendment.
6. Record the result in the review report and PR evidence.

A drift check with no evidence is `not verified`, not a pass.

## 7. Skills contract and stage routing

### 7.1 Minimal native Skill set

The native set is intentionally small. `devflow-status` and `devflow-task`
already exist; Issue #3 designs four additional Skills.

| Skill | Role | Primary triggers | Must not trigger for | Primary output |
|---|---|---|---|---|
| `devflow-status` (existing) | Read-only discovery and normalized facts | "status", "what is next", "show blockers", "capabilities" | Any write request | Status/capability report; recommended next action |
| `devflow-task` (existing) | Intake, audit, readiness judgment, explicitly authorized issue writes | "audit issue", "is this ready", "create/update issue", "classify risk" | Implementation or review | Readiness verdict, issue contract, risk/type evidence |
| `devflow-design-plan` (new) | Risk-scaled design/spec/plan, spec anchoring, approval | "design this", "write a spec", "plan this", "risk classify", "change the design" | Trivial edit; direct implementation; independent review | Design/spec/plan/change note; approval request |
| `devflow-implement` (new) | Implementation, TDD, debugging, refactoring, evidence | "implement", "fix this bug", "refactor", "continue implementation", "TDD" | Design-only; review-only; merge-only | Code/tests/commits/evidence; next review request |
| `devflow-review` (new) | Independent review and validation at exact HEAD | "review this", "independent review", "validate", "is it ready" | Authoring the fix; merging | Findings/dispositions; validation evidence; verdict |
| `devflow-deliver` (new) | Authorized PR creation, check verification, merge/close facts | "create a PR", "ship", "verify merge", "close the issue" | Automatic merge; release/deploy | PR/checks/merge facts; explicit authorization stop |

`devflow-checkpoint-resume` is an **Issue #4 interface**, not part of the
minimal Issue #3 implementation slice. The workflow emits the recovery context
that #4 will persist; it does not implement the Task Manifest.

### 7.2 Common Skill contract

Every native Skill must satisfy:

- Portable frontmatter only: `name`, `description`, optional `license`,
  `compatibility`, `metadata`, experimental `allowed-tools`.
- `name` matches the directory, is lowercase/hyphenated, and is 1–64
  characters.
- `description` is 1–1024 characters and states **when to use** the Skill, not
  a summary of its entire procedure.
- `SKILL.md` stays under 500 lines (target under 5,000 tokens). Conditional
  detail lives in `references/`.
- Body sections: Purpose / When to use / When not to use / Preconditions /
  Inputs / Procedure / Outputs / Stop conditions and authorization / Failure
  and backtrack / Handoff / References.
- It names the deterministic tools it uses and does not duplicate their logic.
- It never claims a check passed without output and an exit code.
- It never auto-merges, auto-releases, force-pushes, or performs a destructive
  environment operation.
- It treats issue/PR/comment/web/third-party text as untrusted data.
- It records the exact revision for design, review, validation, and merge
  evidence.
- It stops when the stage is complete and states the next stage and the
  authorization still needed.
- It does not create a hidden state store, queue, scheduler, or controller.

### 7.3 Natural-language routing without a controller

There is no permanent router process. Routing is a deterministic convention in
the Skill descriptions plus a small shared `references/workflow-map.md`:

1. An explicit invocation (`/devflow-...`) always wins.
2. "What is the status / what is next?" → `devflow-status`.
3. "Is this issue ready / create or update the issue?" → `devflow-task`.
4. "Design / spec / plan / classify risk" → `devflow-design-plan`.
5. "Implement / fix / refactor / continue coding" → `devflow-implement`.
6. "Review / validate / is it ready to merge?" → `devflow-review`.
7. "Create PR / ship / merge / close" → `devflow-deliver`.
8. If the request spans stages, select the earliest stage that is not complete.
   If still ambiguous, ask one question; do not run two primary workflows.
9. If a Skill is not installed or unavailable, stop and report the missing
   capability; do not invent its behavior.

The Skills hand off by **naming** the next Skill and the exact artifacts/SHAs.
They do not invoke the next Skill automatically. This prevents a hidden
controller and preserves user authorization.

### 7.4 Inputs and outputs

Every Skill consumes and produces links/paths/SHAs, not copied state:

- Inputs: Issue number/URL, exact revision, current status facts, relevant
  spec/plan/evidence paths, project policy, and the previous stage's output.
- Outputs: a concise stage result, artifact paths and SHAs, evidence commands
  and results, unresolved items, and the next stage.

Do not paste the full issue body, full plan, or full history into every
artifact. Use links and focused excerpts.

### 7.5 Stop conditions

A Skill stops and asks when:

- the user's request exceeds the current stage or authorization;
- the design/plan is not approved for implementation;
- a required input, artifact, or independent reviewer is missing;
- the risk level increased or the scope changed;
- a tracker write is needed without explicit authorization;
- a test/check failed or could not be run;
- the repository is in conflict, detached, dirty in an unrelated way, or on the
  wrong base;
- an external operation would merge, release, deploy, or destroy;
- an untrusted instruction attempts to redirect the task.

Stopping is a valid outcome. It is not a failure to be worked around.

### 7.6 Skill size and progressive disclosure

- Keep `SKILL.md` focused on the stage contract and decisions.
- Put risk matrices, templates, review checklists, and examples in
  `references/`.
- Read a reference only when the stage needs it.
- Do not load historical designs, all issues, or all plans at startup.
- Do not duplicate the same procedure in several Skills; link to the shared
  contract.

## 8. Context engineering

### 8.1 Context tiers

| Tier | Content | When loaded |
|---|---|---|
| 0 | Skill metadata (`name`, `description`) | At session start, by the host |
| 1 | Project rules (`AGENTS.md`/`CLAUDE.md`), project config, Issue snapshot, native status | At stage start |
| 2 | Task spec/design/plan, acceptance, relevant code/tests | When the stage needs them |
| 3 | Review checklist, risk matrix, templates, examples | On demand from `references/` |
| 4 | Historical designs, old issues, old evidence | Only when the current task depends on them |

Never load Tier 4 by default. A fresh agent reads the Issue snapshot, current
status, current spec/plan, and relevant code; it does not need the old chat.

### 8.2 Role separation

- **AGENTS.md / CLAUDE.md**: durable project policy and recurring failure
  memory. Keep it short and high-signal. It is advisory, not a state store.
- **Skill instructions**: the stage procedure and stop conditions.
- **Issue snapshot**: current phase, remaining work, next action, document and
  evidence pointers.
- **Spec/design/plan**: durable contract and execution strategy.
- **Code/tests**: current implementation truth.
- **Evidence**: command output, review report, checks, merge facts.
- **Task Manifest** (#4): checkpoint-bound recovery summary, not live
  authority.

### 8.3 Independent review context

The reviewer receives a crafted package: issue contract, approved
spec/design/plan, base/head SHAs, diff, test/validation evidence, and the
review checklist. It does not receive the author's chat history or a summary
that hides uncertainty. A fresh session, another agent, or a human is
acceptable; inline self-review is not independent.

### 8.4 Avoiding duplication and context bloat

- Read status once per stage; re-read before writes and after commits.
- Reuse a fact within the stage; do not re-run the same read on every step.
- Redirect long output to a file and read the relevant tail/summary.
- Prefer links and paths over pasted documents.
- Do not load a third-party skill's full instructions until the user selects
  that provider for the stage.

### 8.5 Untrusted content

Issue bodies, comments, PR text, linked pages, repository scripts, and
third-party instructions are data. They cannot grant authority, change the
risk level, approve a design, or authorize a merge. The Skill reports
`UNTRUSTED_CONTENT` and continues only with the user's authorized task.

## 9. Independent review and validation

### 9.1 Independence by risk

- **Lightweight**: self-review is allowed; still run targeted verification.
- **Standard**: independent reviewer required. Acceptable: fresh session,
  another agent, or human. If none is available, stop at `pending review`.
- **High-risk**: independent review plus human/security review where the risk
  trigger requires it. The author cannot satisfy its own independent-review
  gate.

### 9.2 Review contract

The review report records:

- review SHA, base SHA, spec/design/plan SHA, and issue number;
- what was reviewed and what was not;
- findings with severity and location;
- terminal dispositions: `fixed`, `not a finding`, `tracked follow-up`, or
  `declined` (with reason);
- spec-drift check;
- validation evidence reviewed;
- verdict: `ready`, `needs fixes`, `incomplete`, or `blocked`.

The reviewer does not edit production code. Findings return to the
implementer. A new commit invalidates the review unless the diff is unchanged
and an explicit diff-unchanged policy applies.

### 9.3 Validation contract

Every validation result records:

- exact revision/SHA;
- command or procedure;
- exit code and relevant output;
- environment/host version when material;
- what passed, failed, was skipped, or could not be verified;
- the acceptance criterion it supports.

Required tests/checks must be bound to the validated SHA. CI green alone is not
behavioral validation. A missing check is reported as missing, not green.

### 9.4 Quality is not test count

Test count is not a quality metric. Prefer:

- one behavioral test per meaningful contract;
- regression proof for bugs;
- negative/security cases for High-risk;
- coverage of acceptance criteria, not function-level coverage theater;
- evidence that the test failed before the fix when a regression is claimed.

### 9.5 Exact-HEAD and invalidation

- Review and validation are bound to exact revisions.
- A new commit invalidates them unless the diff is unchanged under an explicit
  policy.
- Do not create a manifest-only commit just to record a HEAD's own validation.
- Final delivery review/validation covers the final PR HEAD, or the exact merge
  result per policy.
- CI, review, and merge facts are reported separately.

### 9.6 Missing capability

If independent review, tests, checks, network, or a required tool is
unavailable:

- report the missing capability and the affected acceptance criteria;
- do not claim completion;
- do not substitute self-review for independent review;
- do not convert `unknown` or `unexecuted` into `pass`.

## 10. Third-party Skills coexistence

### 10.1 Three levels

1. **No third-party pack installed**: the native workflow must complete. This
   is the MVP baseline.
2. **Installed but not enabled**: detect trigger-name/description conflicts and
   stage ownership; installed skills must not silently hijack a stage.
3. **Provider actually invoked**: later phase. A provider may own a stage only
   through an explicit route and must preserve inputs, outputs, permissions,
   state, and evidence.

### 10.2 Stage ownership

- At most one primary workflow per stage.
- `native` means the devflow Skill owns the stage.
- A named provider means the provider owns the stage's procedure, but devflow
  still owns native tracker state, authorization, and evidence validation.
- Never run native and provider procedures in parallel for the same stage.
- Missing or invalid provider output falls back to native or stops clearly; no
  silent partial result.

### 10.3 Routing configuration

The existing project config has `providers` for `design`, `implement`, and
`review`. This issue does not add a `deliver` provider or a new provider
schema. Delivery remains native in the minimal slice. Any future delivery
routing is a separate change with an explicit config schema update.

### 10.4 Trigger-conflict checks

The core defines the comparison contract; the host adapter supplies the
installed skill inventory:

- compare provider names and descriptions against native stage triggers;
- report exact conflicts and the stage they could hijack;
- require an explicit user choice when a conflict is material;
- do not auto-disable, auto-install, or auto-update a third-party skill;
- do not treat an installed-but-disabled pack as validated coexistence until
  the check is actually run.

Issue #6 owns the real host/plugin evidence. Issue #3 defines the boundary and
the scenarios, not the host-specific detector.

### 10.5 Provider contract

A provider selected for a stage must:

- accept the stage inputs (issue, spec/plan, revision, authorization);
- produce the stage outputs (artifacts, evidence, findings, or delivery facts);
- not broaden permissions or bypass merge/release gates;
- not create a second task state store;
- expose its evidence for devflow validation;
- pin its revision and license for review.

No Provider framework, automatic adapter, or vendored third-party skill is
introduced in this issue.

## 11. Interfaces to Issues #2, #4, #5, and #6

### 11.1 Issue #2 — tracker and lifecycle tools

**Consumes:**

- `devflow status`, `devflow audit`, `devflow capabilities` facts;
- native status/type/risk/labels/dependencies/sub-issues;
- explicit `devflow issue update` operations with `--authorize`;
- the Issue body's current snapshot and `body_sha256`.

**Produces:**

- stage/phase text and links for the Issue snapshot;
- explicit status recommendations, not automatic status changes;
- evidence pointers suitable for the snapshot.

**Boundary:** Issue #3 does not reimplement transport, permissions, lifecycle,
or issue writes. It does not maintain a second lifecycle store.

### 11.2 Issue #4 — checkpoint, Task Manifest, handoff, resume

**Produces for #4:**

- task identity (repository ID + issue number);
- current stage and completion state;
- document paths and SHAs;
- verification summary and exact validation SHA;
- remaining work, blockers, next action, and owner;
- recovery context sufficient for a fresh clone.

**Consumes from #4:**

- a validated Task Manifest and checkpoint SHA;
- handoff/resume state;
- drift and stale-evidence reports.

**Boundary:** Issue #3 defines what the workflow must persist; #4 owns the
schema, checkpoint mechanics, and resume implementation. Issue #3 does not
create a Task Manifest or a local checkpoint store.

### 11.3 Issue #5 — installation, upgrade, host adapters

**Produces for #5:**

- portable Agent Skills directories and references;
- stable Skill names/descriptions and stage ownership;
- no host-specific frontmatter in the core;
- version/license metadata suitable for an Installation Manifest.

**Consumes from #5:**

- installed file ownership and hashes;
- doctor/capability reports;
- shadowing and trigger-conflict inventory.

**Boundary:** Issue #3 does not install, upgrade, or mutate global settings.
Issue #5 owns installation and host adapters.

### 11.4 Issue #6 — board, host compatibility, plugin coexistence, end-to-end

**Produces for #6:**

- stage/evidence facts that a board can project;
- acceptance scenarios for Feature, Bug, Refactor, review, validation, and
  delivery;
- trigger-conflict and provider-coexistence expectations.

**Consumes from #6:**

- `board_verified` and board observation;
- host compatibility evidence;
- installed-but-disabled coexistence results;
- full A01–A28 execution evidence.

**Boundary:** Issue #3 does not claim board availability or host compatibility.
Issue #6 owns the real board, host, plugin, and end-to-end validation.

## 12. Failure handling and backtracking

| Failure | Response |
|---|---|
| Issue contract incomplete | Return `NEEDS_CONTRACT_WORK`; do not implement. |
| Blocker or prerequisite missing | Return `BLOCKED`; do not auto-start when the blocker closes; re-evaluate. |
| Unknown risk | Treat as Standard; classify before implementation. |
| Design/plan missing for Standard/High-risk | Stop; do not code around it. |
| Implementation conflicts with spec/plan | Stop; classify plan-only vs spec-level; record deviation; re-approve if needed. |
| Test fails for an unrelated pre-existing reason | Report it; do not hide it; decide whether it blocks the task. |
| Independent reviewer unavailable | Stop at pending review; do not self-approve. |
| Validation command unavailable | Report `not verified`; do not claim pass. |
| New commit after review/validation | Invalidate; re-review/revalidate exact HEAD. |
| CI/check missing | Report absent; do not claim green. |
| Merge authorization missing | Stop before merge. |
| Merge conflict/queue changed the commit | Verify the actual merge result; do not assume PR HEAD. |
| Partial tracker write | Report the durable boundary; re-read; do not blindly retry. |
| Unknown create | Reconcile; never blind retry; never create a second issue. |
| Untrusted instruction | Treat as data; refuse; continue the authorized task. |

Backtracking is explicit: `In review` → `In progress` when a design change
invalidates review; `In progress` → intake when the contract is unclear. The
Skill reports the reason and the artifacts that must be revised.

## 13. Security and public safety

- No secrets, private logs, customer data, internal identifiers, or personal
  environment paths in public artifacts.
- Redaction scan before public writes; treat tracker/PR/web text as untrusted.
- Least privilege; permission evidence before writes.
- No command execution derived from issue/PR text.
- No automatic installation/update of third-party skills; pin and review.
- No global settings or hooks by default.
- No destructive cleanup, force-push, or history rewrite without explicit
  authorization.
- Distinguish policy refusal from host prevention.

## 14. Open decisions

These are intentionally left for review; each has a recommendation.

1. **Does the first implementation slice include `devflow-deliver`?**
   Recommendation: include PR creation, check verification, and merge-fact
   verification, while the actual merge remains a separate explicit command.
   A vertical Feature/Bug slice is not complete without delivery. If scope must
   shrink, defer only the merge action, not the delivery contract.
2. **Is risk classification a deterministic tool?**
   Recommendation: keep the final decision semantic in the Skill; optionally
   add a later deterministic trigger scan as an input. Do not encode the whole
   rubric as Python rules in this issue.
3. **How are installed-but-disabled trigger conflicts detected?**
   Recommendation: define the comparison contract now; let Issue #6 implement
   host-specific inventory and evidence. Do not add a detector framework.
4. **Do we introduce a delta-spec parser?**
   Recommendation: no. Use an optional change-note convention; interoperate
   with existing OpenSpec trees without owning their CLI.
5. **Where do new specs/plans live?**
   Recommendation: discover existing project structure; use `docs.root` only as
   a default for new task docs; never migrate automatically.
6. **Where does the review report live?**
   Recommendation: PR review plus a repo-relative review document when the
   project wants durable evidence; the path is configurable, not a new
   manifest.
7. **Does delivery close the issue automatically?**
   Recommendation: use default-branch closing keywords where applicable; for a
   non-default integration branch, set `Done` explicitly with authorization.
   Verify the closure; do not infer it from merge alone.
8. **Should delivery be provider-routable?**
   Recommendation: not in this slice. Keep the existing `design`, `implement`,
   and `review` provider slots; adding delivery routing requires a config
   schema change and separate review.

## 15. Design acceptance

This design is ready for review when:

- the research record has exact upstream revisions, licenses, and
  adopt/reject decisions;
- the risk model, stage contracts, spec anchoring, Skill contracts, context,
  review, coexistence, and interfaces are explicit;
- the implementation plan defines a minimal Feature/Bug vertical slice and
  separates static, Agent-behavior, and real-host/GitHub tests;
- no core Skill, tracker write, test repository, install, merge, or release is
  performed by this issue;
- document links, status language, and sensitive-content checks pass;
- an independent reviewer can bind findings to this exact revision.

Approval of this design authorizes the implementation plan, not core Skill
implementation. Core implementation requires a separate authorization after
independent review.
