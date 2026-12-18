# Product requirements — v0.2 approved

Status: APPROVED v0.2 design contract (2026-12-13). Approved at review HEAD `716da60ce198e6ba8b5ccbeed086064638528ea7`. This approves the product requirements, architecture principles, MVP boundary, and acceptance contract; it does not approve installation, release, or host compatibility claims. Current progress: Issue #2 Slice A/B are implemented and D10 executed representative real-platform main paths; A01–A28 are **not fully accepted**. See `../evidence/d10-20261213t143804z/matrix.md`. The v0.1 record is preserved at [../history/v0.1/product-requirements.md](../history/v0.1/product-requirements.md).

## Product definition

devflow-sop is an independent, general-purpose, public, installable software-engineering SOP and Skills kit for AI coding agents.

It is:

- GitHub-first.
- Skills-first, tools-assisted.
- Agent-agnostic.
- Project-agnostic.
- High cohesion, low coupling.
- Free of mandatory third-party skill-pack dependencies.
- Remote-persistent.
- Session-independent.

It does not introduce a central management agent, a resident scheduler, a second task-management system, or an unnecessary runtime. Superpowers, PRP, and gstack are references and optional capabilities, not dependencies.

## Problem

AI-assisted development scatters intent, plans, progress, validation evidence, and unpushed work across chats, local worktrees, and machine-specific state. A fresh agent or machine may see code but cannot reliably determine what is being built, what is approved, what was verified, what remains, or who owns execution.

The product must make a coding session disposable while keeping the project recoverable.

## Users and outcomes

Individual maintainers and small teams using one or more coding agents across repositories and machines. They need:

- A repeatable, risk-scaled engineering workflow.
- A visible backlog and active work on GitHub.
- Independent review and verifiable evidence.
- Remotely recoverable design, plan, checkpoint, and handoff state.
- Explicit authorization boundaries.
- No forced migration of existing documentation or project conventions.

## Design principles

1. **Native first.** Use GitHub issue status, issue types, issue fields, labels, sub-issues, dependencies, milestones, Projects, and repository boards before adding structured metadata.
2. **One source per fact.** Native GitHub fields own lifecycle and classification. Git owns versioned artifacts and execution checkpoints. PRs and CI own integration and verification facts. Boards are projections. No independently maintained duplicate state.
3. **Minimal extension.** Add only metadata GitHub cannot express: execution owner/session, checkpoint branch/base/recorded SHA, document and evidence pointers, a historical verification summary, and an optional checkpoint-bound recovery summary. Store it in a Git Task Manifest, never as an authoritative JSON block in the issue. The issue body carries the human-readable current task snapshot, including remaining work and next step. A checkpoint-bound recovery summary is historical fallback context, not live task-state authority.
4. **Skills for judgment; tools for mechanics.** Requirements, design, planning, implementation, debugging, TDD, review, and handoff are skills. Validation, capability detection, checkpoint mechanics, and installation ownership are deterministic tools.
5. **Risk-scaled.** Lightweight, Standard, and High-risk have different documentation, review, and approval requirements.
6. **Explicit authority.** Read-only by default. Every write, merge, close, or destructive action has a scoped authorization.
7. **Honest concurrency.** Git branch pushes provide conditional updates; GitHub issue metadata does not. Never claim atomic CAS for issue fields or status.
8. **Public safety.** Tracker text and third-party skills are untrusted. No secrets or private data in public artifacts.
9. **Portable core.** Core skills follow the Agent Skills specification. Claude Code is the first target host for validation, not a core dependency.
10. **Agile and minimal.** Optimize time from requirement to safe delivery. Apply KISS, YAGNI, DRY, minimal necessary process, and Stop When Done; do not maximize documents, approvals, or review rounds.
11. **Native capabilities, evidence reuse, automation.** Reuse existing Skills/tools/Git/GitHub/CI, reusable evidence at the same revision/scope, and deterministic automation before adding mechanisms or repeating checks.

## Functional requirements

### FR-01 — Read-only discovery and status

Read open tasks, issue status, type, fields, labels, dependencies, sub-issues, milestones, owners, linked PRs, checks, and recent activity without modifying anything. Report inaccessible sources, stale evidence, statusless issues, and capability gaps. Produce a normalized view and a recommended next action.

### FR-02 — Intake and classification

Create, audit, and update issues with explicit authorization.

- Minimum contract: Problem, Why, Outcome, Acceptance.
- Classification: issue type (`Task`/`Bug`/`Feature`), sub-kind (feature, bug, refactor, debt, research, review) via labels when needed, and risk (`Lightweight`/`Standard`/`High-risk`).
- Readiness verdicts: `READY`, `NEEDS_CONTRACT_WORK`, `BLOCKED`, `NO_ACTION`.
- Detect duplicates and check prerequisites in the repository, not only in linked issues.
- Audit mode performs no GitHub writes.
- Update mode refreshes before writing, preserves unrelated content, uses existing labels, and reads back every changed field.

### FR-03 — Dependencies and decomposition

Use native blocked-by/blocking relationships and parent/sub-issue relationships. Do not auto-start a task when a blocker closes; recompute readiness. Respect native limits (100 sub-issues per parent, eight levels). Cross-repository dependencies are out of MVP scope until verified.

### FR-04 — Native lifecycle

Use the seven native issue statuses as the authoritative lifecycle:

| Native status | Meaning in devflow-sop |
|---|---|
| Backlog | Captured, not ready |
| Todo | Ready/planned |
| In progress | Design, planning, or implementation underway |
| In review | Review/validation underway |
| Done | Integrated and closed as completed |
| Not planned | Rejected, obsolete, or intentionally not done |
| Duplicate | Duplicate of another issue |

- Accept native automatic transitions (assignment, linked PR, review readiness).
- Set status explicitly only when native automation does not produce the required state: `Done` after authorized integration, `Not planned` on rejection, `Duplicate` with the duplicate issue, or `In progress` when a design change invalidates review.
- `Blocked` is not a status. Use native dependencies and, optionally, a `devflow:blocked` label. The issue keeps its phase status.
- Design/plan sub-phases are represented by versioned documents, the issue body's current snapshot, and the Task Manifest's checkpoint metadata when a checkpoint is used, not by custom statuses. The seven statuses are fixed and cannot be customized.
- Handle statusless older issues explicitly; do not assume every issue has a status.
- Native status changes, PR readiness, CI green, and PR merge are facts, not engineering acceptance results. `Done`, review approval, validation evidence, and merge must be reported separately. Engineering acceptance requires the task's review and validation contract; no single native event substitutes for it.

### FR-05 — Risk-scaled design, specification, and planning

- **Lightweight:** documentation/test-only or a small local change with bounded, reversible impact and no real security, authentication/permission, data-integrity, compatibility, isolation, destructive, or release exposure. No design document or plan required; the selected evidence surface (issue, artifact/PR, or checkpoint when recovery is needed) carries problem, fix, and evidence. No PR is forced by default.
- **Standard:** normal feature, bug fix, refactor, test infrastructure, or bounded/reversible API, CLI, docs, dependency, or CI adjustment. A concise change note or short plan is recorded when nontrivial, with acceptance and validation. An explicit task implementation authorization covers in-scope planning, implementation, tests, independent review coordination, and fixes without a separate design-approval pause.
- **High-risk:** actual authentication/authorization, secrets, permissions, security boundaries, persisted data/schema/migrations or data integrity/loss, destructive or irreversible operations, incompatible public API/CLI/wire/protocol behavior or material compatibility risk, concurrency/ownership correctness, cross-repository trust boundaries, broad shared architecture/safety isolation, or actual release/publish/deploy or supply-chain security behavior. Requires an approved design, rollback plan, independent review, risk-appropriate specialized validation, and human approval for integration.
- API/CLI/dependency/CI categories are assessment signals, not automatic High-risk triggers; classify by actual impact, security, compatibility, reversibility, data integrity, and blast radius. When unsure between Lightweight and Standard, choose Standard; suspected High-risk impact permits read-only investigation and requires approval before sensitive changes.
- Small tasks must not be forced through a full PRD.

> Issue #16 clarification (2026-12-18): risk classification is impact-based,
> Standard in-scope work is autonomous under explicit task authorization,
> validation considers Risk-based, Affected-based, and Stage-based dimensions
> with layered host CI expectations, and
> Agile/KISS/YAGNI/DRY/minimal-process/native-first/evidence-reuse/automation-first
> principles apply. Canonical details are in
> [`risk-matrix.md`](../../skills/_shared/references/risk-matrix.md) and
> [`delivery-selection.md`](../../skills/_shared/references/delivery-selection.md).
> Historical v0.2 approval facts remain preserved.

> Issue #14 clarification (2026-12-18): evidence may live in the issue,
> checkpoint/handoff, artifact, or PR as selected by the stage/delivery mode;
> a PR is not required by default. See
> [`issue-14-delivery-boundaries-design.md`](issue-14-delivery-boundaries-design.md).

### FR-06 — Native engineering execution

Provide a complete baseline for design, planning, implementation, testing, debugging, refactoring, and verification without mandatory external skill packs. Risk-scaled verification and root-cause debugging contracts apply; avoid ceremonial RED/GREEN or duplicate checks when existing evidence is valid. Verification considers three independent dimensions: Risk-based depth, Affected-based scope (direct changes, transitive dependencies, business impact), and Stage-based timing (local, PR/affected CI, integration, release, scheduled/nightly). Use affected-scope tests, incremental builds, and valid evidence reuse; expand or fall back to full validation when impact cannot be determined reliably. Hosts may use layered CI models without a fixed five-layer mandate and may use optional tools such as Moonrepo, Nx, Cargo, or pnpm; DevFlow SOP does not build dependency graphs, affected engines, build systems, schedulers, or CI platforms. Optional providers may replace a stage only when they preserve the core inputs, outputs, permissions, and evidence contract.

### FR-07 — Remote checkpoint and recoverable persistence

Persist design, plan, acceptance evidence, and execution metadata in Git on a task branch when recovery, handoff, or an explicit persistence request requires it.

- Ordinary completed Lightweight/Standard tasks are not forced to create a Task Manifest, checkpoint, or handoff; their Issue snapshot, selected artifact, and PR/CI/evidence surfaces are sufficient. A Task Manifest/checkpoint/handoff used for cross-agent or cross-machine recovery retains the complete recovery contract below, including synchronized structured snapshot fields and `ISSUE_DRIFT` detection.

- Use two distinct manifests:
  - **Installation Manifest:** kit version, source revision, installed file ownership, and hashes. Used by install, doctor, upgrade, and uninstall.
  - **Task Manifest:** only the recovery-necessary metadata that cannot be obtained directly from GitHub or Git.
- The Task Manifest contains only: task identity, execution owner/session, checkpoint branch/base/recorded checkpoint SHA, document paths and SHAs, a historical verification summary, and an optional checkpoint-bound recovery summary.
- The recovery summary may include completed items, remaining items, blockers, and next step, bound to the recorded checkpoint revision. It is historical fallback context, not live task-state authority. Prefer existing plan/evidence/checkpoint artifacts; exact fields are deferred to Issue #4.
- The `recovery` field may be optional in the schema, but an unfinished checkpoint that claims cross-machine recovery capability must include sufficient persistent recovery context. Do not claim A06/A12 passed when the required recovery summary is missing. Issue #4 implements this constraint.
- The Task Manifest must not duplicate live status, type, risk, labels, dependencies, milestone, or live PR/CI state. The issue body remains the current human-readable snapshot.
- The issue body carries the human-readable current task snapshot, including remaining work and next step.
- If a push succeeds but the Issue update fails, the checkpoint-bound recovery summary is the fallback for a fresh clone; the clone must report the Issue drift.
- The Task Manifest is not a second task state system. Do not generalize its JSON schema into a state-management framework before the core design requires it.
- Avoid HEAD self-reference: record the checkpoint SHA that was actually pushed and verified, but always resolve the current remote HEAD by querying Git. Never treat a recorded SHA as the live head.
- A checkpoint does not require a PR.
- Verify the recorded remote SHA after push. If any step fails, report the actual durable boundary; do not claim atomic Git/GitHub writes.
- Local state is cache only and must be reconstructible.

### Revision semantics

| Term | Meaning |
|---|---|
| Checkpoint revision | The code/document/evidence commit SHA verified and recorded in the Task Manifest |
| Manifest commit | The commit that contains the Task Manifest; its own SHA is not recorded in the manifest |
| Actual remote HEAD / PR HEAD | The live ref resolved from Git/GitHub |
| Validation SHA | The exact revision a validation command or check ran against |
| Review SHA | The exact revision a reviewer reviewed |
| Merge commit | The final integration commit; may differ from PR HEAD under a merge queue |

- Final delivery validation and review cover the final PR HEAD, or the exact merge result per policy. The exact-head gate is not lowered; a valid independent review at the same exact HEAD, acceptance scope, baseline, and risk conditions may be reused for final integration, adding only integration facts.
- Final CI and review facts are persisted in PR/CI; do not create a new Git commit solely to record a HEAD's own validation result.
- If a Task Manifest update creates a new HEAD, revalidate and re-review per the evidence invalidation policy. Avoid an infinite manifest-update/revalidation loop.
- The Task Manifest records the checkpoint revision and a historical verification summary; it does not need to record the final HEAD's own validation.

### FR-08 — Independent review and validation

- Lightweight tasks may self-review.
- Standard and High-risk tasks require an independent reviewer (not the author's execution context) when a design, stage, or final review is required/performed. The reviewer may be a fresh session, another agent, or a human.
- Design review and stage review are on demand, not mandatory stages. Final integration review is the exact-HEAD gate when integrating; a valid independent review at the same exact HEAD, acceptance scope, baseline, and risk conditions may be reused rather than repeated.
- Without subagents, use an independent new session, another agent, or a human reviewer.
- If required independent review capability is unavailable, stop at pending review and do not claim completion.
- Inline self-review must not be presented as independent review.
- Review is bound to an exact revision and to the risk-appropriate contract/design revision.
- Findings require terminal dispositions: fixed, not a finding, tracked follow-up, or declined with a reason.
- Required checks and evidence are bound to the reviewed SHA. A new commit invalidates review and checks unless the diff is unchanged by an explicit policy, or evidence is validly reused at the same exact revision/scope.
- Validation depth is risk-scaled; reuse valid deterministic evidence and do not repeat checks for role or stage ceremony.
- CI success alone does not prove behavioral compliance.

### FR-09 — PR, CI, authorization, merge, and close

- Create PRs only with explicit authorization. No automatic merge, release, or deployment.
- Verify required checks against the final PR head and the merge result.
- Every merge requires a separate, explicit authorization gate, for every risk level. Merge is not included in a task-level authorization. High-risk merges additionally require human approval.
- Task-level authorization may cover the current issue's ongoing maintenance, code changes, targeted tests, staged commit/push, and PR creation. It does not cover merge, release, deploy, or destructive environment operations.
- Future automatic merge is allowed only as an explicit, user-enabled policy; it is not a default.
- After merge, verify the merge fact: PR merged, merge commit SHA, target branch, required checks, and issue state/status.
- Closing keywords work only when the PR targets the default branch. For a non-default integration branch, set `Done` explicitly with authorization.
- Close as `Not planned` or `Duplicate` with the appropriate native status; `Duplicate` requires the duplicate issue.
- Distinguish implemented, committed, pushed, PR open, checks passed, merged, released, and deployed.

### FR-10 — Board and views

- The MVP must include a basic board experience when a board layout is available, and at minimum a compatible task-list view. A board is claimed only after `board_verified`.
- Support three capability tiers, in order:
  1. **Native:** native Issue Status + repository board.
  2. **Projects:** native Issue Status + Projects with Status sync enabled.
  3. **Compatible:** when native status or board features are unavailable, Issues + labels + available saved views.
- Distinguish capability levels explicitly:
  - `lifecycle_available`: native status or labels can represent the lifecycle.
  - `task_list_available`: a filtered issue list is available.
  - `board_available`: an actual board layout exists.
  - `board_verified`: the board was enabled and observed.
- The Compatible tier guarantees lifecycle and task-list capability, not a board layout. If no board layout exists, report "no board available" and do not claim a visual board.
- The three tiers are not equivalent visual boards; do not claim board availability until it is observed.
- Every repository has exactly one lifecycle-state authority. Do not maintain multiple independent state systems.
- Missing Projects scope must not block the core development flow.
- Issue statuses and repository boards are public preview; detect capability and degrade explicitly.
- Repository board creation is a one-time UI setup. The kit provides setup guidance and verifies the data; it must not claim an unactivated board as complete.
- Optional Projects: project creation, repository linking, board view creation, and item addition can be automated with GraphQL and `project` scope. Projects Status sync must be enabled once in the project's Workflows UI; no update mutation was found. When sync is enabled, Project Status is a projection, not an independent source.
- If Projects sync is not enabled, do not write Project Status independently. Use the repository board or the compatible tier.
- No manual dual entry. Advanced automation, cross-repository aggregation, and advanced views are post-MVP.

### FR-11 — Handoff and resume

A fresh agent or machine, with no old chat or local state, must be able to:

- Resolve the task by repository identity and issue number.
- Read native status, type, risk, dependencies, and linked PRs/checks live from GitHub.
- Read the issue body's current snapshot, including remaining work and next step.
- If the Issue snapshot is stale or the post-push update failed, read the checkpoint-bound recovery summary from the Task Manifest and report the drift.
- Fetch the task branch and resolve the actual remote HEAD; never trust a recorded checkpoint SHA as the live head.
- Read the Task Manifest and the design/plan/evidence at their recorded SHAs.
- Reconstruct completed work, remaining work, blockers, and next action.
- Warn about local-only work, missing dependencies, stale evidence, and divergent branches.
- Transfer ownership explicitly.

### Evidence durability

SHA-pinned links are not permanent storage. Recovery is guaranteed only while the referenced Git object remains reachable and a ref or branch retains it.

| State | Recovery guarantee |
|---|---|
| Merged history | Durable while the repository history is retained |
| Retained task branch | Recoverable while the ref exists |
| Deleted unmerged branch | Not guaranteed; objects may become unreachable |
| CI artifacts and logs | Ephemeral, 90-day default; not durable evidence |
| SHA-pinned link | Only as durable as the underlying object and ref |

- Do not delete the only remote recovery point without explicit authorization.
- After task completion, ensure long-term necessary design and evidence enter persistent history or have an explicit retention policy.
- Do not claim that deleting a branch preserves committed evidence. A deleted unmerged branch may make its objects unreachable.

### FR-12 — Installation, upgrade, and uninstall

- Project-level installation is the first MVP installation mode to be validated.
- The architecture retains project-level installation, user-level shared installation, and host-native plugin distribution. The MVP need not implement all three.
- The core must not be bound to a project directory or to the Claude Code plugin format.
- Version pinning, an Installation Manifest with file ownership and hashes, dry-run, conflict detection, idempotent upgrade, and safe uninstall.
- Preserve existing `AGENTS.md`, `CLAUDE.md`, settings, skills, and user edits.
- Provide a doctor that checks kit version, hashes, host/CLI versions, token scopes, native capability availability, and shadowed skills.
- Do not write global settings or hooks by default.
- Uninstall removes only provably owned files; modified or unowned files are left and reported.

### FR-13 — Host portability

Core skills follow the Agent Skills specification and use only portable metadata. Claude Code is the first target host for validation. No host is claimed validated until acceptance evidence exists. Host-specific hooks, subagents, session-start injection, and plugin packaging are adapters, not core requirements. Other hosts remain unvalidated until tested; unsupported capabilities must degrade clearly.

### FR-14 — Optional integrations

Optional providers are selected explicitly per stage. Distinguish three levels:

1. **No third-party skill pack installed:** the native flow works. This is required for the MVP.
2. **Installed but not enabled:** coexistence and trigger-conflict checks are required for the MVP; installed plugins must not silently hijack a stage.
3. **Provider actually invoked:** enhanced integration with Superpowers, PRP, gstack, or another provider is a later phase and is not required for the native MVP.

At most one primary workflow runs per stage. A provider must preserve core inputs, outputs, permissions, and evidence. Missing providers fall back to native. No automatic installation, update, or execution of third-party skills; pin revisions and review licenses. Do not block the native MVP on an unimplemented third-party adapter, and do not ignore trigger conflicts from installed plugins.

## State and persistence responsibilities

| Fact | Authority | Projection / evidence |
|---|---|---|
| Lifecycle status | GitHub issue status | Repository board; optional Projects Status sync; compatible labels only when native status is unavailable |
| Type | GitHub issue type | Labels for sub-kind only |
| Risk | GitHub issue field if configured; otherwise labels | Board filter/view |
| Dependencies | GitHub blocked-by/blocking | Board blocked indicator |
| Decomposition | GitHub parent/sub-issues | Native progress |
| Milestone | GitHub milestone | Optional grouping |
| Current human snapshot, remaining work, next step | Issue body | Human-readable; not a machine state authority |
| Checkpoint-bound historical recovery summary | Task Manifest at the recorded checkpoint | Historical fallback; not live authority |
| Execution owner/session | Git Task Manifest, plus issue assignee as declaration | Issue comment/body pointer |
| Checkpoint branch/base/recorded SHA | Git Task Manifest | Actual remote HEAD is always queried live |
| Design/plan/evidence | Git at a commit | SHA-pinned links in the issue |
| Verification history | Git Task Manifest summary + live PR checks | CI run, artifacts (ephemeral) |
| Installation ownership | Installation Manifest | Doctor/upgrade/uninstall |
| Integration/merge fact | PR state and merge commit | Issue status/state |
| Board | Repository board, Projects projection, or compatible saved views | Derived from native status |

Local state is cache. It must never be the only copy of a required fact.

## Authorization

- Read-only discovery is the default.
- Task-level authorization may cover the current issue's ongoing maintenance, code changes, targeted tests, staged commit/push, and PR creation.
- Merge, release, deploy, and destructive environment operations each require a separate authorization. Merge is never included in task-level authorization.
- Every merge requires explicit authorization at every risk level; High-risk merges additionally require human approval.
- Future automatic merge is allowed only as an explicit, user-enabled policy.
- A task record is context, not authority to expand scope.
- Issue assignment is a coordination declaration, not a lock.
- Record approval evidence with identity, scope, and revision where possible.

## Concurrency and ownership

- A single execution owner is declared in the issue and the Git Task Manifest.
- Git branch pushes provide a real conditional update: a non-fast-forward push is rejected. Use this for checkpoints; never force-push.
- A recorded checkpoint SHA is historical. The actual remote HEAD must be queried live and must not be inferred from the Task Manifest.
- GitHub issue status, type, fields, labels, and body have no documented conditional-write guarantee. A residual race window exists between read and write.
- Use pre-write reads, post-write reads, and explicit conflict reporting. Do not claim atomic CAS for GitHub metadata.
- GitHub automation and humans may change status independently. The SOP reads native status and does not fight automatic transitions.
- On conflict: stop, report the observed revisions, re-read, reconcile or create a new checkpoint, and ask a human if two writers disagree. Do not introduce a database, lock service, or scheduler.

## Non-functional requirements

- GitHub-first; GitHub is not replaced.
- No mandatory Superpowers, PRP, gstack, memory plugin, proprietary coordinator, or central runtime.
- Project- and host-agnostic; no fixed languages, paths, branch names, test commands, or identities.
- Least privilege; documented scopes and capability checks.
- Public-by-default documentation with secret redaction; private security reports use a private channel.
- Risk-adaptive overhead; Agile delivery, KISS, YAGNI, DRY, minimal necessary process, native capabilities first, evidence reuse, and automation first.
- English canonical documentation; Chinese entry point; user-facing interaction may use the user's language.
- No second progress database, no resident scheduler, no offline write queue that becomes a second state store.

## Non-goals

- A mandatory PM agent, controller, scheduler, hosted service, or second progress database.
- Automatic product decisions, automatic merge, automatic release, or automatic deployment.
- Recovering work that was never persisted.
- A wholesale rewrite of third-party skill packs.
- Custom GitHub issue statuses (the platform exposes seven fixed statuses).
- Cross-repository aggregation or advanced boards in the MVP.
- Requiring owner-level issue field/type management scopes for the core workflow.
- A generic JSON state-management schema or framework.
- Multiple independent lifecycle-state systems in one repository.
- A Task Manifest that presents a checkpoint-bound recovery summary as live authority, or that duplicates live native status, type, risk, labels, dependencies, milestone, or live PR/CI state.

## MVP scope

### Included

- One host targeted for validation: Claude Code; no host is claimed validated before evidence.
- One repository, one execution owner, single-repository tasks.
- Read-only discovery and status.
- Issue creation, classification, intake, readiness, dependencies, and basic sub-issues.
- Native status lifecycle with automatic transitions.
- Risk: Lightweight / Standard / High-risk.
- Requirements/spec/plan.
- Native design, implementation, debugging, testing.
- Remote checkpoint via Git Task Manifest, with a separate Installation Manifest.
- Independent review and validation for Standard/High-risk.
- PR, CI, separately authorized merge, merge-fact verification, and issue close. Every merge is explicitly authorized; High-risk merges additionally require human approval.
- Board tiers: native repository board, optional Projects with Status sync, and compatible Issues/labels/saved views. The active board must actually be enabled and verified.
- Handoff and cross-machine recovery.
- Project-level installation first, with the architecture retaining user-level and host-native plugin distribution.
- Version pinning, doctor, idempotent upgrade, safe uninstall.
- Native flow with no third-party pack; installed-but-disabled coexistence and trigger-conflict checks.
- Optional Claude Code plugin packaging for user-level distribution.

### Excluded

- Multi-host validation.
- Global installer or global hooks.
- Cross-repository dependencies, sub-issue aggregation, or Projects aggregation.
- Advanced Projects automation and views.
- Automatic merge, release, or deployment.
- Actual third-party provider invocation (routing and installed-but-disabled coexistence checks are in the MVP; provider invocation is post-MVP).
- Forced migration of existing documentation.
- Custom issue statuses.

### MVP success

A clean Claude Code host with no third-party skill packs can install the kit, initialize a repository, take a feature and a bug through risk-appropriate flows, use the highest available capability level (a verified board, or a compatible task list with "no board" reported), review and validate, save a remote checkpoint, merge with explicit authorization, close the issue, and resume from a separate fresh clone and fresh agent without old session state.

The MVP must also demonstrate:

- Unauthorized writes are refused or reported as host-prevented.
- A stale Task Manifest or divergent branch is detected.
- A push succeeds but the Issue update fails; a fresh clone still recovers the latest persisted checkpoint-bound recovery summary and reports the Issue drift.
- A concurrent Git push is rejected without data loss.
- A native status automatic transition is accepted without duplicate state.
- Missing capabilities (scopes, fields, Projects, board API) are reported and degraded safely.
- The active capability level is reported; a board is claimed only if `board_verified`; a filtered issue list is not called a board.
- Every merge has an explicit authorization record; High-risk merges have human approval.
- The Task Manifest contains no native status/type/risk/labels/dependencies/milestone/live PR/CI fields.
- No secret or private data is published.

## Open decisions and accepted directions

See [v0.2 decision proposals](../decisions/v0.2-decision-proposals.md).

Accepted directions: D2, D3, D5, D6, D7, D8, D9, D12, D13. D4 accepts project-level installation first while retaining user-level and plugin architecture. D11 accepts repository board default + optional Projects + a compatible fallback tier. D14 is conditionally accepted with separate Installation and Task Manifests.

Still needed before implementation:

- The bounded language spike for deterministic tools (D5). The spike does not block architecture approval.
- Separate authorization to create a test repository and run remote write tests (D10).
- The module-level Task Manifest schema/fields/path detailed design in Issue #4.
- The module-level Installation Manifest schema/ownership/file-handling detailed design in Issue #5.
- The exact active-board setup and observation check.
- The MVP default is project-level installation first; user-level and plugin distribution remain architecture options.

Issue #1 does not need to complete every module-level detailed design before the architecture is approved. These are implementation and detail gates; they do not block the approved overall architecture.

## Related documents

- [GitHub native capabilities research](../research/github-native-capabilities.md)
- [Reference workflow source review](../research/reference-workflows-source-review.md)
- [Skills, tools, and distribution research](../research/skills-tools-and-distribution.md)
- [Architecture v0.2](../architecture/overview.md)
- [Acceptance v0.2](../validation/acceptance.md)
