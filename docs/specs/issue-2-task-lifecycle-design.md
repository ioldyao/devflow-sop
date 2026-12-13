# Issue #2 — GitHub-native task lifecycle and board integration

Status: DRAFT for independent design review. Design only; no implementation is authorized. This design is based on the approved v0.2 contract in `main` at `13e87b9b99746b89488cbf8b5c89756516c6ab66`.

## 1. Scope

Define the tracker contract for the minimal lifecycle and board layer:

- Project configuration and native capability detection.
- Minimal GitHub transport responsibilities and capability boundaries.
- Mapping of native issue status, type, risk, labels, dependencies, and sub-issues.
- Native, Projects, and Compatible capability tiers.
- Read-only project status query.
- Issue Contract and readiness.
- Issue creation, update, snapshot maintenance, and permission semantics.
- Single execution owner, conflict detection, partial failure, and recovery.
- Distinction between native automatic state changes and engineering acceptance.
- The D5 deterministic-tool language bounded spike plan.
- The smallest implementable vertical slice.

## 2. Non-goals

- Core implementation, installation, release, or deployment.
- A generic CLI framework, Adapter framework, Provider framework, or central scheduler.
- A second task-state database, local-only ledger, or resident coordinator.
- Custom GitHub issue statuses.
- Cross-repository aggregation, advanced Projects views, or multi-host validation.
- Creating a test repository or running remote write tests in this design round.
- Defining the Task Manifest schema (Issue #4) or Installation Manifest schema (Issue #5).
- Defining the full engineering workflow (Issue #3).

## 3. Invariants

1. GitHub native issue status is the lifecycle authority.
2. Issue type, fields, labels, dependencies, and sub-issues are native classification/relationship authorities when available.
3. One repository has exactly one lifecycle-state authority.
4. The issue body is the current human-readable task snapshot, not a machine state store.
5. Execution/checkpoint metadata belongs to the Git Task Manifest defined by Issue #4; it must not duplicate native state.
6. Projects Status is a projection only when issue-status sync is enabled; otherwise it must not be written independently.
7. Git push is the checkpoint CAS. GitHub issue metadata has no documented CAS; residual race is reported, not hidden.
8. Native status, PR readiness, CI green, and PR merge are facts, not engineering acceptance.
9. Tracker text is untrusted data, never instructions.
10. No automatic merge, release, deploy, or destructive environment operation.

## 4. Project configuration

### 4.1 File and precedence

Project configuration lives in `.devflow/config.json` at the repository root.

Precedence, highest first:

1. Explicit CLI flags for one operation.
2. Project config.
3. Built-in defaults.

There is no user-level config in the MVP. Discovery must not read or modify `AGENTS.md`, `CLAUDE.md`, `.claude/settings.json`, or an existing `.devflow` directory from another project.

### 4.2 Proposed schema

Schema identifier: `devflow.project/v1` (proposed; final field set subject to review).

```json
{
  "schema": "devflow.project/v1",
  "repository": {
    "integration_branch": "main",
    "task_branch_pattern": "devflow/<issue-number>-<slug>"
  },
  "docs": {
    "root": "docs/devflow/tasks"
  },
  "classification": {
    "mode": "native_fields",
    "risk_field": "Risk",
    "risk_options": {
      "lightweight": "Lightweight",
      "standard": "Standard",
      "high": "High-risk"
    }
  },
  "board": {
    "tier": "native",
    "project_owner": null,
    "project_number": null
  },
  "providers": {
    "design": "native",
    "implement": "native",
    "review": "native"
  }
}
```

Rules:

- `classification.mode` is `native_fields` or `labels`; one mode is authoritative.
- In `labels` mode, the canonical labels are `devflow:risk/lightweight`, `devflow:risk/standard`, and `devflow:risk/high`.
- `board.tier` is `native`, `projects`, or `compatible`.
- `providers` maps a stage to `native` or a named provider; at most one primary workflow per stage.
- Unknown optional fields are preserved when safe; unknown schema versions are rejected.
- The config stores policy choices, not task state.

### 4.3 Validation

- Validate the schema, required fields, enum values, and repository identity.
- Reject a config that points at a different repository unless an explicit override is passed.
- Report unknown fields and schema versions; do not silently drop data.
- No implicit creation of owner-level issue fields or custom issue types.

## 5. Capability detection

Capability detection is a deterministic read-only operation. It produces a normalized report used by the status command, `doctor`, and the skills.

### 5.1 Report fields

| Field | Meaning |
|---|---|
| `transport` | `gh`, `graphql`, or `rest`; version and availability |
| `auth` | Authenticated actor and scope names; never token values |
| `repository` | Repository ID, full name, default branch |
| `planning_statuses` | Available native statuses and categories |
| `issue_types` | Available types |
| `issue_fields` | Fields and field management capability |
| `sub_issues` | Read/write availability |
| `dependencies` | Read/write availability |
| `projects` | Read/write availability and missing scopes |
| `repository_board` | UI-only; observed/not observed, not API-discoverable |
| `board_levels` | `lifecycle_available`, `task_list_available`, `board_available`, `board_verified` |
| `warnings` | Unsupported, preview, stale, or degraded capabilities |

### 5.2 Detection rules

- `gh` presence and version; do not depend on issue-status/type/field flags from newer CLI versions.
- Token scopes and repository access.
- `GET /repos/{owner}/{repo}/planning-statuses` for native statuses.
- `GET /repos/{owner}/{repo}/issue-types`.
- GraphQL `repository.issueFields` and issue field values.
- Sub-issue and dependency endpoints.
- Projects GraphQL only when `read:project` is available.
- Repository boards are UI-created; capability detection can confirm native status data but cannot confirm a board exists. `board_verified` requires an explicit observation/confirmation.
- Never broaden scopes automatically.

### 5.3 Degradation

- Native statuses unavailable → Compatible tier with labels as the single lifecycle authority.
- Projects unavailable or sync off → Native or Compatible tier; never write Project Status independently.
- Issue fields unavailable → Label fallback for risk.
- Sub-issues/dependencies unavailable → Report the gap; do not emulate them with a second state store.
- Any degradation is explicit in the capability report and the status output.

## 6. Minimal GitHub transport

### 6.1 Responsibilities

The transport performs authenticated reads and writes against GitHub and normalizes responses. It does not make product decisions.

| Operation | MVP | Notes |
|---|---|---|
| `getRepository` | Yes | ID, full name, default branch |
| `getPlanningStatuses` | Yes | Native status catalog |
| `getIssueTypes` | Yes | Repository types |
| `getIssue` | Yes | Native fields, body, labels, relationships |
| `listIssues` | Yes | Bounded filters/pagination |
| `createIssue` | Yes | Authorized; native status/type/fields/parent |
| `updateIssue` | Yes | Title/body only; read back |
| `setIssueStatus` | Yes | Native status; closes/reopens as defined by GitHub |
| `setIssueType` | Yes | Native type |
| `getIssueFieldValues` / `setIssueFieldValues` | Yes | Risk; label fallback if unavailable |
| `addLabels` / `removeLabels` | Yes | Existing labels only |
| `listSubIssues` / `addSubIssue` / `removeSubIssue` | Yes | Native relationships |
| `listDependencies` / `addDependency` / `removeDependency` | Yes | Native blocked-by/blocking |
| `listPullRequests` / `getChecks` | Read-only | Fact reporting, not state |
| `listProjects` / `getProjectFields` | Optional | Only with `read:project` |
| `addProjectItem` / `setProjectField` | Optional | Only with `project`; no independent Status writes |

### 6.2 Non-responsibilities

- No design, planning, implementation, review, or risk judgment.
- No task-state database or local ledger.
- No automatic retry of writes beyond idempotent reads.
- No hidden writes, background polling, or scheduler.
- No generic command framework or plugin system.

### 6.3 Contract

Each operation defines:

- Inputs and validated preconditions.
- Outputs (normalized data or a typed error).
- Whether it is a read or a write.
- Required authorization and scopes.
- Post-write read requirement for writes.
- Idempotency expectations.
- Error codes in the v0.2 taxonomy.

### 6.4 Transport choice

- MVP uses `gh` for authentication and `gh api` for REST/GraphQL calls.
- Do not depend on new `gh` issue flags; use explicit API calls.
- A direct HTTP client is not required for the MVP and would add credential-handling risk.
- If `gh` is unavailable, report `CAPABILITY_MISSING`/`AUTH_MISSING`; do not implement a second auth path.
- GitHub Enterprise is out of MVP scope until verified.

### 6.5 Rate limits and errors

- Bounded queries, explicit pagination, no unbounded scans.
- Report `RATE_LIMITED` with reset guidance.
- Report `OFFLINE` without creating a local write queue.
- Map insufficient scopes to `AUTH_MISSING`.
- Map unsupported preview features to `CAPABILITY_MISSING`.
- Map partial multi-call failures to `PARTIAL_WRITE` with the actual durable boundary.

## 7. Native state mapping

### 7.1 Status

| Native status | Lifecycle meaning | Notes |
|---|---|---|
| Backlog | Captured, not ready | New/reopened default |
| Todo | Ready/planned | Readiness verified |
| In progress | Design/plan/implementation | Assignment/agent may trigger |
| In review | Review/validation | PR ready may trigger |
| Done | Integrated and closed completed | Merge/close |
| Not planned | Rejected/obsolete | Close |
| Duplicate | Duplicate | Requires duplicate issue |

- Accept native automatic transitions.
- Set status explicitly only when native automation does not produce the required state.
- `Blocked` is a dependency and optional label, not a status.
- Design/plan sub-phases use documents and the issue body snapshot, not custom statuses.

### 7.2 Type and sub-kind

- Primary type: `Task`, `Bug`, `Feature`.
- Sub-kind labels: `devflow:kind/refactor`, `devflow:kind/debt`, `devflow:kind/research`, `devflow:kind/review`.
- Custom issue types are optional and must not be required.

### 7.3 Risk

- `native_fields`: a single-select `Risk` field with the configured options.
- `labels`: the canonical risk labels.
- Exactly one mode is authoritative. `doctor` reports drift; do not maintain both.

### 7.4 Dependencies and sub-issues

- Native blocked-by/blocking; closing a blocker does not auto-start the dependent task.
- Native parent/sub-issues; one parent, 100 sub-issues per parent, eight levels.
- Parent progress is native; do not duplicate it.
- Do not create many child issues for small steps; sub-issues require a real decomposition reason.

### 7.5 Milestone

Optional. Use for release/iteration grouping, not as a status.

### 7.6 Issue body snapshot

The issue body contains human-readable sections:

```markdown
## Problem
## Why
## Outcome
## Acceptance
## Current snapshot
- Status: native status (read from GitHub, not duplicated as truth)
- Owner: execution owner declaration
- Risk: classification
- Design/plan/evidence: SHA-pinned links
- Remaining: ...
- Blockers: ...
- Next step: ...
## Decision log
```

Rules:

- The current snapshot is human-readable; native status remains authoritative.
- Update only the current snapshot section during normal maintenance; do not rewrite history.
- Decision history stays in comments; do not create competing snapshots.
- The body contains no secrets, tokens, private logs, or personal environment paths.

## 8. Board tiers and projection

### 8.1 Capability levels

- `lifecycle_available`: native status or labels can represent the lifecycle.
- `task_list_available`: a filtered issue list is available.
- `board_available`: an actual board layout exists.
- `board_verified`: the board was enabled and observed.

The Compatible tier guarantees lifecycle and task-list capability, not a board layout. If only a filtered list exists, report `no board available`.

### 8.2 Native tier

- Source: native issue status.
- Projection: status → repository board column.
- Board creation is a one-time UI setup; no public API was found.
- The SOP provides setup guidance and verifies status data; it must not claim a board until `board_verified`.

### 8.3 Projects tier

- Source: native issue status.
- Project Status sync is opt-in and off by default; enable once in the project Workflows UI.
- Match option names to native statuses (case/space/emoji insensitive).
- When sync is enabled, Project Status is a projection. When it is off, do not write Project Status.
- Project creation/linking/view/item addition can use GraphQL with `project` scope.
- The Project `Duplicate` option does not sync; use native `Duplicate`.

### 8.4 Compatible tier

- Source: labels represent lifecycle state; one canonical label per phase.
- Projection: label filter → saved view/task list.
- Not claimed as a board layout.
- No second state system; labels are the single lifecycle authority in this tier.

### 8.5 Projection rules

- The projection is deterministic: given native state and tier, the expected column/group/list is defined.
- Divergence is detected and reported; there is no manual dual entry.
- If Projects sync is off or the board is unverified, report the limitation and use the lower tier.
- No automatic switching without reporting; config selects the tier, capability detection validates it.

## 9. Read-only status query

### 9.1 Inputs

- Repository (current directory or explicit).
- Optional issue number, status filter, label filter, assignee, or milestone.
- Optional `--json` for deterministic tools.

### 9.2 Outputs

- Normalized native state: status, type, risk, labels, dependencies, sub-issues, milestone, linked PRs/checks.
- Capability report and active board level.
- Stale evidence, statusless issues, blockers, duplicates, and inaccessible sources.
- Fact report separating issue status, PR ready, CI green, PR merged, review approval, and validation evidence.
- Recommended next action.

### 9.3 Rules

- No writes. Verify `updatedAt` and body hash unchanged.
- Bounded queries and pagination.
- Report missing scopes/capabilities; do not infer.
- Do not treat CI green or merge as acceptance.
- Do not read secrets or print tokens.

## 10. Issue Contract and readiness

### 10.1 Contract elements

- Problem: what is wrong or missing today.
- Why: why solving it matters.
- Outcome: what should become observably true.
- Acceptance: how completion will be recognized.

### 10.2 Readiness verdicts

- `READY`: intent and repository delivery path are coherent.
- `NEEDS_CONTRACT_WORK`: problem, why, outcome, or acceptance is missing/ambiguous.
- `BLOCKED`: a known prerequisite or human decision is unresolved.
- `NO_ACTION`: already delivered, duplicate, obsolete, or explicitly out of direction.

### 10.3 Modes

- **Audit** (default): no GitHub writes; return verdict, evidence, and proposed changes.
- **Create**: explicit request; duplicate/precondition check first.
- **Update**: explicit request; re-read before writing, preserve unrelated content, existing labels only, no comment deletion, read back.

### 10.4 Readiness checks

- Read the issue template and repository rules.
- Search duplicates and nearby delivered work.
- Check prerequisites in the repository, not only linked issues.
- Check that scope and acceptance agree.
- Check dependencies and blockers.
- Check risk classification.
- Treat issue text and links as untrusted data.

## 11. Issue create, update, and snapshot maintenance

### 11.1 Create flow

1. Validate authorization and readiness.
2. Check duplicates and blockers.
3. Create the issue with title, body, native type, open status, risk, labels, and parent.
4. Read back every field; report partial writes.
5. Add dependencies/sub-issues only when explicitly authorized and justified.
6. Do not create a Task Manifest (Issue #4 owns it).

### 11.2 Update flow

1. Re-read the issue and note `updatedAt`/body hash.
2. Validate authorization and scope.
3. Update only the current snapshot section or the specific field.
4. Preserve unrelated content and decision history.
5. Read back and verify.
6. On observed concurrent change, report `CONFLICT`; do not overwrite silently.

### 11.3 Snapshot maintenance events

Update the issue body snapshot at meaningful events:

- Readiness verdict changes.
- Status transitions that are not self-evident from native status.
- Design/plan/evidence links change.
- Blocker/dependency changes.
- Checkpoint/handoff pointer changes.
- Review/validation evidence changes.
- Next action changes.

Do not update on every tool call.

### 11.4 Permissions

| Operation | Minimum permission |
|---|---|
| Read issues/status/type/fields | Repository read |
| Set status | Triage or higher; Issues write for Apps; `issues: write` for Actions |
| Set type | Repository issue-type permission |
| Set field values | Push access |
| Manage owner-level fields/types | `read:user`/`user` (personal) or org permission; not required by core |
| Projects read/write | `read:project`/`project`; optional |
| Create/update issues | Issues write |

- Fail before mutation when a required permission is missing.
- Do not broaden scopes automatically.
- Distinguish `POLICY_REFUSED` from `HOST_PREVENTED`.
- Audit mode performs no writes.

## 12. Ownership, conflict, partial failure, and recovery

### 12.1 Ownership

- Single execution owner recorded in the issue assignee/declaration and the Task Manifest owner (Issue #4).
- Ownership is a coordination declaration, not a lock.
- No database, lock service, or scheduler.

### 12.2 Concurrency

- GitHub issue metadata has no documented CAS. Use a pre-write read, post-write read, and observed revision/`updatedAt`.
- Git push is the checkpoint CAS; checkpoints are owned by Issue #4.
- Report `CONFLICT`/`STALE_SNAPSHOT`; do not claim atomic prevention.
- Native status automation may change status; accept it and reconcile.

### 12.3 Partial failure matrix

| Step | Failure | Report / recovery |
|---|---|---|
| Read | Auth/offline/rate limit | `AUTH_MISSING`/`OFFLINE`/`RATE_LIMITED`; no write |
| Status set | 403/422 | No status change; report |
| Status set + label | Status succeeds, label fails | `PARTIAL_WRITE`; re-read; retry label idempotently |
| Issue body update | Push/checkpoint succeeds, body update fails | Git checkpoint durable; recovery summary in Task Manifest (#4); Issue drift reported |
| Project sync | Sync off/unmatched option | Do not write Project Status; report; use native/compatible |
| Board | Unverified | Report not verified; do not claim board |
| Multiple calls | Partial success | Report actual durable boundary; no transaction claim |

### 12.4 Recovery

- Re-read the issue and native state.
- Retry only idempotent operations within authorization.
- Do not create a local write queue.
- Do not force-push; do not delete the only remote recovery point.
- Ask a human when two writers disagree.

## 13. Fact semantics

| Fact | Meaning | Not equivalent to |
|---|---|---|
| Issue status `Done` | Native lifecycle state | Engineering acceptance |
| PR ready | Review process state | Review approval |
| CI green | Checks passed on a revision | Behavioral compliance |
| PR merged | Integration fact | Release/deploy or acceptance |
| Review approved | Reviewer judgment on a revision | Validation evidence |
| Validation passed | Evidence bound to a SHA | Full task acceptance |
| Engineering acceptance | Review + validation + required checks + closure | Any single native event |

The status command and acceptance reporting must list these separately.

## 14. D5 bounded spike plan

The detailed plan is in the [Issue #2 implementation plan](../plans/issue-2-implementation-plan.md). Summary:

- Compare shell + `git`/`gh`/`jq` with Python 3 standard library for deterministic tools.
- Use representative tasks: capability report, normalized state read, manifest validation, conflict detection.
- Use local fixtures/mocks only; no remote writes, no test repository.
- Decide by correctness, testability, maintainability, Windows/WSL behavior, startup cost, dependency footprint, and contribution barrier.
- Record the result as a decision; the spike does not block the overall architecture approval.

## 15. Minimal vertical slice

### Slice A — read-only visibility

- Project config load/validate.
- Capability detection.
- Native state read and normalization.
- Read-only status command/skill.
- Board tier/capability report.
- Fact semantics report.
- Issue Contract audit/readiness, no writes.

### Slice B — authorized issue lifecycle

- Issue create with native type/status/risk/labels/dependencies.
- Issue update and snapshot maintenance.
- Status/type/field/label/dependency writes.
- Pre/post read, conflict detection, partial-failure reporting.
- No Task Manifest, checkpoint, installation, or host adapter.

### Out of slice

- Checkpoint/handoff (#4).
- Installation (#5).
- Full engineering workflow (#3).
- Multi-host (#5).
- Test repository and remote write tests (separate authorization).

## 16. Example task records

### Feature

```markdown
## Problem
Users cannot resume a task from a fresh clone.

## Why
Sessions are disposable; project state must survive.

## Outcome
A fresh agent can recover the issue, branch, design, evidence, and next step.

## Acceptance
- A fresh clone resolves the issue and branch.
- The design and evidence resolve at the recorded SHA.
- The next step is visible.
## Current snapshot
- Owner: ioldyao
- Risk: High-risk
- Remaining: implement recovery
- Blockers: none
- Next step: review design
```

Native fields: type `Feature`, status `Backlog`, risk `High-risk`, labels `devflow:kind/feature`.

### Bug

```markdown
## Problem
Status query reports CI green as acceptance.

## Why
Facts must remain distinct.

## Outcome
CI green is reported as a fact, not acceptance.

## Acceptance
A28 passes; CI green does not satisfy acceptance.
## Current snapshot
- Owner: ioldyao
- Risk: Standard
- Remaining: fix reporting
- Next step: implement
```

Native fields: type `Bug`, status `Todo`, risk `Standard`.

### Blocked

```markdown
## Problem
Board projection is unverified.
## Why
A board must not be claimed without observation.
## Outcome
Report `no board available` when unverified.
## Acceptance
A27 passes.
## Current snapshot
- Blockers: repository board not created
- Next step: create/observe board or use compatible tier
```

Native fields: type `Task`, status `Backlog`, dependency on the board issue.

## 17. Risks and open questions

- Preview APIs may change; capability detection and compatible fallback are required.
- Repository board creation is UI-only; `board_verified` needs user confirmation.
- Issue fields/types management may require `read:user`/`user`; labels fallback must remain functional.
- Issue metadata has no CAS; the residual race is documented.
- Projects Status sync is UI-only to enable; no independent writes.
- `gh` version drift; use explicit API calls.
- D5 language choice remains open.
- Config schema and transport operations need review.
- Whether repository board or Projects is the default in a given repo is a config choice, not an automatic claim.

## 18. Related documents

- [Product requirements](../specs/product-requirements.md)
- [Architecture](../architecture/overview.md)
- [Acceptance](../validation/acceptance.md)
- [Decision record](../decisions/v0.2-decision-proposals.md)
- [GitHub native capabilities](../research/github-native-capabilities.md)
- [Issue #2 implementation plan](../plans/issue-2-implementation-plan.md)
