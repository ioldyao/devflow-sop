# Issue #2 — GitHub-native task lifecycle and board integration

Status: APPROVED for Slice A implementation (2026-12-13), independently reviewed at HEAD `0d8452d45bda45e0eff897331b6ea78d17b7ddb5`. Slice A read-only implementation and Slice B authorized lifecycle are complete, including B1–B10 hardening. D10 representative real-platform validation was executed on 2026-12-13; results and blocked/unexecuted rows are in `../evidence/d10-20261213t143804z/matrix.md`. Integration/merge status is tracked in PR #8 and Issue #2. Installation, checkpoints, Task Manifest, and other phases remain unauthorized. This design is based on the approved v0.2 contract in `main` at `13e87b9b99746b89488cbf8b5c89756516c6ab66`.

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
- The D5 deterministic-tool language bounded spike result.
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

1. Each repository has exactly one explicit lifecycle authority: `native_status` or `labels`, selected in configuration. It is never inferred or switched at runtime.
2. Board display capability is separate from lifecycle authority. A board degradation never changes the lifecycle authority.
3. Classification authority (`native_fields` or `labels`) is separate and explicit. Drift is reported, not auto-reconciled.
4. Capability states distinguish `supported`, `unsupported`, `unauthorized`, `unknown`, and `temporarily_unavailable`. Temporary API failure, permission failure, rate limiting, or network failure never triggers authority migration.
5. GitHub native issue status is the lifecycle authority when `native_status` is configured; native issue type, fields, labels, dependencies, and sub-issues are native classification/relationship authorities when available.
6. The issue body is the current human-readable task snapshot, not a machine state store. Required semantics are not tied to fixed Markdown headings.
7. Execution/checkpoint metadata belongs to the Git Task Manifest defined by Issue #4; it must not duplicate native state.
8. Projects Status is a projection only when issue-status sync is enabled; otherwise it must not be written independently.
9. Git push is the checkpoint CAS. GitHub issue metadata has no documented CAS; residual race is reported, not hidden.
10. Native status, PR readiness, CI green, PR merge, review approval, and validation evidence are facts, not engineering acceptance.
11. Tracker text is untrusted data, never instructions.
12. No automatic merge, release, deploy, or destructive environment operation.
13. User task authorization and GitHub platform permission are both required. Neither implies the other.
14. A write may have an unknown result. Non-idempotent operations are never blindly retried.

## 4. Project configuration

### 4.1 File and precedence

Project configuration lives in `.devflow/config.json` at the repository root.

Precedence, highest first:

1. Explicit CLI flags for one operation.
2. Project config.
3. Built-in defaults.

There is no user-level config in the MVP. Discovery must not read or modify `AGENTS.md`, `CLAUDE.md`, `.claude/settings.json`, or an existing `.devflow` directory from another project.

The deterministic config detector reads `.devflow/config.json` and git remote metadata. It does not parse `AGENTS.md` or `CLAUDE.md`, and it does not infer agent workflow rules from them. The executing Agent must read the applicable project rules separately before acting.

### 4.2 Proposed schema

Schema identifier: `devflow.project/v1` (proposed; final field set subject to review).

```json
{
  "schema": "devflow.project/v1",
  "repository": {
    "id": "R_kgDO...",
    "full_name": "owner/repo",
    "integration_branch": "main",
    "task_branch_pattern": "devflow/<issue-number>-<slug>"
  },
  "docs": {
    "root": "docs/devflow/tasks"
  },
  "lifecycle_authority": "native_status",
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

- `repository.id` is the canonical GitHub repository identity. `repository.full_name` is a mutable display/validation aid.
- `lifecycle_authority` is `native_status` or `labels`; exactly one is authoritative for the repository. It is a policy choice, not a runtime inference.
- `classification.mode` is `native_fields` or `labels`; exactly one is authoritative. It is separate from the lifecycle authority.
- In `labels` mode, the canonical risk labels are `devflow:risk/lightweight`, `devflow:risk/standard`, and `devflow:risk/high`.
- `board.tier` is `native`, `projects`, or `compatible`. It controls display/projection only; it does not change the lifecycle or classification authority.
- `providers` maps a stage to `native` or a named provider; at most one primary workflow per stage.
- Unknown optional fields are preserved when safe and reported; unknown schema versions are rejected.
- The config stores policy choices, not task state.

### 4.3 Repository identity and target resolution

- The current repository is the local Git worktree. The target repository is the GitHub repository identified by config or an explicit flag. They are related but not identical, especially with forks.
- Canonical identity is the GitHub repository ID. The full name is mutable after rename or transfer and is a display/validation aid.
- Target precedence for an operation: an explicit `--repo owner/name` flag; otherwise the configured repository identity; otherwise stop. Writes never infer the target solely from the current `origin`.
- Read-only discovery may inspect `origin`, `upstream`, and all remotes to propose a target and detect a fork. A proposal is not authorization; the target must be confirmed in config or by an explicit flag before a write.
- Fork: if the configured target is a fork and an upstream exists, use the configured target and report the upstream. Do not silently retarget to upstream.
- Rename/transfer: resolve by repository ID. If the ID matches and the full name changed, report the change and require an authorized config update. If the ID does not match, stop.
- Validate repository existence and access with a read call. Distinguish not-found from permission-denied. Do not broaden scopes or probe writes to infer permission.
- The deterministic detector reads config and git remote metadata. It does not read or interpret `AGENTS.md`, `CLAUDE.md`, or other agent workflow rules. The executing Agent must read the applicable project rules as part of its workflow.

### 4.4 Validation

- Validate the schema, required fields, enum values, and repository identity.
- Require explicit `lifecycle_authority` and `classification.mode`; do not infer either from feature availability.
- Reject a config that points at a different repository unless an explicit override is passed.
- Reject an unknown schema version. Preserve and report unknown optional fields; do not silently drop data.
- Reject conflicting authority modes (for example, a config that claims both native status and labels are authoritative, or both native fields and labels for risk).
- No implicit creation of owner-level issue fields or custom issue types.

## 5. Capability detection

Capability detection is a deterministic read-only operation. It produces a normalized report used by the status command, `doctor`, and the skills.

### 5.1 Report fields

| Field | Meaning |
|---|---|
| `transport` | `gh`, `graphql`, or `rest`; version and availability |
| `auth` | Authenticated actor and auth method; never token values |
| `permission_evidence` | Scope/resource/permission evidence and observed responses; not a scope-only inference |
| `repository` | Repository ID, full name, default branch |
| `authority` | Configured `lifecycle_authority`, `classification.mode`, and `board.tier` |
| `capability_states` | Per-feature state: `supported`, `unsupported`, `unauthorized`, `unknown`, or `temporarily_unavailable` |
| `planning_statuses` | Available native statuses and categories |
| `issue_types` | Available types |
| `issue_fields` | Fields and field management capability |
| `sub_issues` | Read/write availability |
| `dependencies` | Read/write availability |
| `projects` | Read/write availability and missing scopes |
| `repository_board` | UI-only; observed/not observed, not API-discoverable |
| `board_levels` | `lifecycle_available`, `task_list_available`, `board_available`, `board_verified` |
| `warnings` | Unsupported, preview, stale, degraded, or unknown capabilities |

### 5.2 Capability state and permission evidence

Capability states are evidence, not an instruction to change authority:

| State | Meaning | Authority migration? |
|---|---|---|
| `supported` | Feature was observed working | Not applicable |
| `unsupported` | Feature is confirmed absent for this repository/account | Never automatic; only an explicit config change/migration |
| `unauthorized` | Feature exists but the current credential lacks permission | Never automatic; report the exact evidence; do not broaden scopes |
| `unknown` | Cannot be determined (UI-only, insufficient evidence, unverified) | Never automatic; report unknown |
| `temporarily_unavailable` | 5xx, rate limit, network failure, timeout, or transient auth service failure | Never automatic; retry a read later or report |

Rules:

- A temporary failure, permission failure, rate limit, or network failure must not trigger a lifecycle or classification authority change.
- Board display capability can degrade independently; it does not change lifecycle authority.
- Native fields versus labels is an explicit classification choice. Do not maintain both or auto-fallback.
- The permission model must distinguish credential types: classic PAT, fine-grained PAT, GitHub App, Actions token, OAuth, and unknown.
- Permission evidence is the combination of auth method, scope/resource permission evidence, and the actual observed response. Classic PAT scopes are not a universal permission model; fine-grained tokens, Apps, Actions tokens, and OAuth expose different permission evidence.
- Do not probe permissions with unauthorized writes. Read-only calls and documented permissions are the evidence; a write response is evidence only after an authorized write.
- If permission state cannot be established, report `insufficient_evidence` or `unknown`, not a guess.

### 5.3 Detection rules

- `gh` presence and version; do not depend on issue-status/type/field flags from newer CLI versions.
- Authenticated actor, auth method, and available permission evidence.
- `GET /repos/{owner}/{repo}/planning-statuses` for native statuses.
- `GET /repos/{owner}/{repo}/issue-types`.
- GraphQL `repository.issueFields` and issue field values.
- Sub-issue and dependency endpoints.
- Projects GraphQL only when `read:project` is available.
- Repository boards are UI-created; capability detection can confirm native status data but cannot confirm a board exists. `board_verified` requires an explicit observation/confirmation.
- Never broaden scopes automatically.
- Detection is read-only. Do not infer permission from a failed write probe.

### 5.4 Degradation

- Degradation is reported, not silently applied. No authority changes automatically.
- If the configured lifecycle authority is unavailable, report the mismatch and stop lifecycle writes. Switching to the other authority is an explicit, authorized config change/migration.
- Board degradation (for example, an unverified repository board or missing Projects scope) changes only the display/tier report. It does not switch native status to labels.
- If native fields are unavailable and `native_fields` is configured, report the gap and stop risk-field writes. Switching to labels requires an explicit, authorized config change; do not maintain both modes.
- If native issue type, dependencies, or sub-issues are unavailable, report `unknown`/`unsupported` for those facts. Do not emulate them with labels, a local ledger, or a second state store.
- If Projects is unavailable or sync is off, optional Projects is disabled; native/compatible lifecycle continues.
- Temporary API failure, permission failure, rate limit, or network failure is reported as `temporarily_unavailable`/`unauthorized`; it is not a reason to migrate authority or create a local write queue.

## 6. Minimal GitHub transport

### 6.1 Responsibilities

The transport performs authenticated reads and writes against GitHub and normalizes responses. It does not make product decisions.

| Operation | MVP | Notes |
|---|---|---|
| `getRepository` | Yes | ID, full name, default branch |
| `resolveRepositoryIdentity` | Yes | Target by ID; inspect remotes/forks; validate; no write guessing |
| `getPlanningStatuses` | Yes | Native status catalog |
| `getIssueTypes` | Yes | Repository types |
| `getIssue` | Yes | Native fields, body, labels, relationships |
| `listIssues` / `searchIssues` | Yes | Bounded filters/pagination; duplicate candidates and unknown-result reconciliation |
| `createIssue` | Yes | Authorized; native status/type/fields/parent; non-idempotent |
| `updateIssue` | Yes | Title/body only; read back |
| `setIssueStatus` | Yes | Native status; closes/reopens as defined by GitHub |
| `setIssueType` | Yes | Native type |
| `getIssueFieldValues` / `setIssueFieldValues` | Yes | Risk; explicit classification mode only |
| `addLabels` / `removeLabels` | Yes | Existing labels only |
| `previewLabelSetup` / `ensureLabels` | Yes | Compatible tier; preview, explicit authorization, create missing only, preserve existing |
| `listSubIssues` / `addSubIssue` / `removeSubIssue` | Yes | Native relationships |
| `listDependencies` / `addDependency` / `removeDependency` | Yes | Native blocked-by/blocking |
| `listPullRequests` / `getChecks` | Read-only | Fact reporting, not state |
| `listProjects` / `getProjectFields` | Optional | Only with `read:project` |
| `addProjectItem` / `setProjectField` | Optional | Only with `project`; no independent Status writes |

### 6.2 Non-responsibilities

- No design, planning, implementation, review, risk judgment, duplicate judgment, or prerequisite judgment.
- No task-state database or local ledger.
- No automatic authority switching or fallback.
- No automatic retry of non-idempotent writes.
- No permission discovery through unauthorized write probes.
- No hidden writes, background polling, or scheduler.
- No generic command framework or plugin system.

### 6.3 Contract

Each operation defines:

- Inputs and validated preconditions.
- Outputs (normalized data or a typed error).
- Whether it is a read or a write.
- Required user authorization and platform permission evidence.
- Post-write read requirement for writes.
- Idempotency expectations.
- A write outcome of `confirmed_success`, `confirmed_failure`, `partial_success`, or `unknown`.
- How an `unknown` outcome is reconciled by reading remote facts before any retry.
- Error codes in the v0.2 taxonomy.

### 6.4 Transport choice

- MVP uses `gh` for authentication and `gh api` for REST/GraphQL calls.
- Do not depend on new `gh` issue flags; use explicit API calls.
- Do not assume the credential is a classic PAT. Report auth method and permission evidence; fine-grained PAT, GitHub App, Actions token, and OAuth expose different evidence.
- A direct HTTP client is not required for the MVP and would add credential-handling risk.
- If `gh` is unavailable, report `CAPABILITY_MISSING`/`AUTH_MISSING`; do not implement a second auth path.
- GitHub Enterprise is out of MVP scope until verified.

### 6.5 Rate limits and errors

- Bounded queries, explicit pagination, no unbounded scans.
- Report `RATE_LIMITED` with reset guidance.
- Report `OFFLINE` without creating a local write queue.
- Map insufficient permission evidence to `AUTH_MISSING` or `PERMISSION_UNKNOWN`; do not claim a universal scope model.
- Map unsupported preview features to `CAPABILITY_MISSING`.
- Map repository identity mismatch to `IDENTITY_MISMATCH`; do not switch targets.
- Map an unavailable configured authority to `AUTHORITY_UNAVAILABLE`; do not migrate authority.
- Map a lost response, timeout, or connection drop to `RESULT_UNKNOWN`. Reconcile by reading remote facts; never blindly retry a non-idempotent create.
- Map partial multi-call failures to `PARTIAL_WRITE` with the actual durable boundary.

## 7. Native state mapping

### 7.1 Status

`native_status` is the primary authority used when configured. It uses the native status catalog and accepts native automatic transitions.

| Native status | Lifecycle meaning | Notes |
|---|---|---|
| Backlog | Captured, not ready | New/reopened default |
| Todo | Ready/planned | Readiness verified |
| In progress | Design/plan/implementation | Assignment/agent may trigger |
| In review | Review/validation | PR ready may trigger |
| Done | Integrated and closed completed | Merge/close |
| Not planned | Rejected/obsolete | Close |
| Duplicate | Duplicate | Requires duplicate issue |

`labels` is an explicit alternative authority. It uses exactly one canonical lifecycle label:

| Canonical label | State | Category |
|---|---|---|
| `devflow:status/backlog` | Backlog | backlog |
| `devflow:status/todo` | Todo | planned |
| `devflow:status/in-progress` | In progress | started |
| `devflow:status/in-review` | In review | started |
| `devflow:status/done` | Done | completed |
| `devflow:status/not-planned` | Not planned | not_planned |
| `devflow:status/duplicate` | Duplicate | duplicate |

Compatible-mode semantics:

- Exactly one lifecycle label is expected. Multiple lifecycle labels produce `status_conflict` and `status_unknown`; the tool must not choose one silently.
- No lifecycle label produces `status_unknown`; do not default to Backlog.
- To close, apply exactly one terminal label (`done`, `not-planned`, or `duplicate`) and close the issue, then read back. To reopen, remove the terminal label, apply exactly one open-state label, and reopen; both close and reopen require explicit authorization.
- `duplicate` requires a duplicate issue reference in the body or a comment. If the reference is missing, block rather than guessing.
- Labels are the single lifecycle authority in `labels` mode; they are not a second state store beside native status.
- Switching between `native_status` and `labels` is an explicit, authorized config change/migration. It is never an automatic response to an API failure.

Additional rules:

- Accept native automatic transitions.
- Set status explicitly only when native automation does not produce the required state.
- `Blocked` is a dependency and optional label, not a status.
- Design/plan sub-phases use documents and the issue body snapshot, not custom statuses.

### 7.2 Type and sub-kind

- Primary type: `Task`, `Bug`, `Feature`.
- Sub-kind labels: `devflow:kind/refactor`, `devflow:kind/debt`, `devflow:kind/research`, `devflow:kind/review`.
- Custom issue types are optional and must not be required.
- If native issue types are unavailable, report `type_unknown`. Do not present a sub-kind label as the native type.
- Sub-kind labels may be used when explicitly configured; they are supplementary classification, not a substitute for the native type.

### 7.3 Risk

- `native_fields`: a single-select `Risk` field with the configured options.
- `labels`: the canonical risk labels.
- Exactly one mode is authoritative. `doctor` reports drift; do not maintain both.
- If the configured mode is unavailable, report the gap and stop risk writes. Do not automatically copy native values to labels or labels to native fields. Switching modes requires an explicit, authorized config change.

### 7.4 Dependencies and sub-issues

- Native blocked-by/blocking; closing a blocker does not auto-start the dependent task.
- Native parent/sub-issues; one parent, 100 sub-issues per parent, eight levels.
- Parent progress is native; do not duplicate it.
- If native dependencies or sub-issues are unavailable, report `unknown`/`unsupported` for those facts. Do not emulate them with labels, comments, or a local ledger.
- Do not create many child issues for small steps; sub-issues require a real decomposition reason.

### 7.5 Milestone

Optional. Use for release/iteration grouping, not as a status.

### 7.6 Issue body snapshot

The issue body contains human-readable sections. The headings below are a recommended shape, not a completeness test. Readiness is semantic: an issue that states the problem, why it matters, the intended outcome, and acceptance in equivalent prose can be `READY`. Do not reject an issue solely because it uses different headings or no headings.

```markdown
## Problem
## Why
## Outcome
## Acceptance
## Current snapshot
- Status: native status or lifecycle label (read from GitHub, not duplicated as truth)
- Owner: execution owner declaration
- Risk: classification
- Design/plan/evidence: SHA-pinned links
- Remaining: ...
- Blockers: ...
- Next step: ...
## Decision log
```

Rules:

- The current snapshot is human-readable; the configured lifecycle authority remains authoritative.
- Update only the current snapshot section during normal maintenance; do not rewrite history.
- Decision history stays in comments; do not create competing snapshots.
- The body contains no secrets, tokens, private logs, or personal environment paths.

## 8. Board tiers and projection

### 8.1 Capability levels

- `lifecycle_available`: the configured lifecycle authority can represent the lifecycle.
- `task_list_available`: a filtered issue list is available.
- `board_available`: an actual board layout exists and is supported/observed.
- `board_verified`: the board was enabled and observed.

These are display/availability facts. They do not select or change the lifecycle authority. A board tier is configured; capability detection reports its actual state. The Compatible tier guarantees lifecycle and task-list capability, not a board layout. If only a filtered list exists, report `no board available`.

### 8.2 Native tier

- Requires `lifecycle_authority: native_status`. If configured otherwise, report the mismatch; do not switch authority.
- Source: native issue status.
- Projection: status → repository board column.
- Board creation is a one-time UI setup; no public API was found.
- The SOP provides setup guidance and verifies status data; it must not claim a board until `board_verified`.

### 8.3 Projects tier

- Requires `lifecycle_authority: native_status`. If configured otherwise, report the mismatch; do not switch authority.
- Source: native issue status.
- Project Status sync is opt-in and off by default; enable once in the project Workflows UI.
- Match option names to native statuses (case/space/emoji insensitive).
- When sync is enabled, Project Status is a projection. When it is off, do not write Project Status.
- Project creation/linking/view/item addition can use GraphQL with `project` scope.
- The Project `Duplicate` option does not sync; use native `Duplicate`.
- If `read:project`/`project` is unavailable, optional Projects is disabled; native lifecycle continues.

### 8.4 Compatible tier

- Requires `lifecycle_authority: labels`. If configured otherwise, report the mismatch; do not switch authority.
- Source: labels represent lifecycle state; one canonical label is the single lifecycle authority.
- Exactly one lifecycle label is expected. Multiple labels produce `status_conflict`/`status_unknown`; missing labels produce `status_unknown`. Do not choose a default.
- Close/reopen semantics follow section 7.1: terminal labels for close, exactly one open-state label for reopen, explicit authorization for either.
- `duplicate` requires a duplicate issue reference. `not-planned` is the terminal rejection/obsolete state.
- If native issue type is unavailable, report `type_unknown`. If dependencies or sub-issues are unavailable, report `unknown`; do not emulate them with labels or comments.
- Projection: label filter → saved view/task list. Not claimed as a board layout.
- No second state system; labels are the single lifecycle authority in this tier.

Compatible-mode setup contract:

1. Preview the required labels: name, color, description, and whether each already exists.
2. Check for conflicts with existing labels and preserve existing label definitions and project config.
3. Require explicit authorization before creating any label.
4. Create only missing labels; do not overwrite existing labels; read back every created label.
5. Do not depend on the Issue #5 installer. Manual label creation remains valid; the setup operation is small, bounded, and independently authorized.

### 8.5 Projection rules

- The projection is deterministic: given the configured tier and observed state, the expected column/group/list is defined.
- Divergence is detected and reported; there is no manual dual entry.
- If Projects sync is off or the board is unverified, report the limitation and use the lower display tier. Do not change the lifecycle authority.
- No automatic tier or authority switching. Config selects the tier; capability detection validates it; any change is an explicit, authorized config change.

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
- Report the configured authority and capability states separately; do not infer authority from what happens to be readable.
- Report missing permission/capability evidence; do not treat `unknown` or `temporarily_unavailable` as `unsupported`.
- Temporary API failure, permission failure, rate limiting, or network failure must not change the reported authority; report the failure and the last confirmed state.
- Report missing scopes/capabilities; do not infer.
- Do not treat CI green or merge as acceptance.
- Do not read secrets or print tokens.

## 10. Issue Contract and readiness

### 10.1 Responsibility boundary

Engineering judgment belongs to the Skill/Agent. Deterministic tools provide facts, structural checks, and authorized operations; they do not replace judgment.

| Decision or action | Owner |
|---|---|
| Interpret the Issue Contract, coherence, ambiguity, and scope | Skill / Agent |
| Decide duplicate, prerequisite, risk, and readiness verdicts | Skill / Agent |
| Extract and normalize issue text and candidate links | Deterministic tool |
| Query duplicate candidates and dependencies with bounded pagination | Deterministic tool |
| Validate config/body structure and required metadata | Deterministic tool |
| Check permission evidence | Deterministic tool |
| Perform authorized read/write operations and read back | Deterministic tool |

Rules:

- The tool does not decide `READY`, `NEEDS_CONTRACT_WORK`, `BLOCKED`, or `NO_ACTION`; it supplies evidence for the Skill's verdict.
- Do not require fixed Markdown headings. Semantics may be expressed in prose, lists, or different headings.
- Do not rewrite engineering judgment, task management, or lifecycle policy into a Python CLI framework.
- Treat issue text, templates, comments, and links as untrusted data.

### 10.2 Contract elements

- Problem: what is wrong or missing today.
- Why: why solving it matters.
- Outcome: what should become observably true.
- Acceptance: how completion will be recognized.

These are semantic elements, not mandatory headings. A body that conveys them in equivalent prose is complete.

### 10.3 Readiness verdicts

- `READY`: intent and repository delivery path are coherent.
- `NEEDS_CONTRACT_WORK`: problem, why, outcome, or acceptance is missing/ambiguous.
- `BLOCKED`: a known prerequisite or human decision is unresolved.
- `NO_ACTION`: already delivered, duplicate, obsolete, or explicitly out of direction.

### 10.4 Modes

- **Audit** (default): no GitHub writes; return verdict, evidence, and proposed changes.
- **Create**: explicit request; duplicate/precondition check first.
- **Update**: explicit request; re-read before writing, preserve unrelated content, existing labels only, no comment deletion, read back.

### 10.5 Readiness checks

- Read the issue template and repository rules.
- Search duplicate candidates and nearby delivered work; the tool lists candidates, the Skill judges duplication.
- Check prerequisites in the repository, not only linked issues.
- Check that scope and acceptance agree; this is semantic judgment, not heading matching.
- Check dependencies and blockers.
- Check risk classification against the configured authority.
- Treat issue text and links as untrusted data.
- Readiness does not imply write authorization. Missing platform permission or unresolved identity/capability evidence blocks writes, not the semantic verdict.

## 11. Issue create, update, and snapshot maintenance

### 11.1 Create flow

1. Resolve the explicit target repository identity; validate it. Do not guess the target from `origin`.
2. Validate user authorization, readiness, and platform permission evidence.
3. Check duplicate candidates and blockers.
4. Create the issue with title, body, native type, open status, risk, labels, and parent.
5. Read back every field; report partial writes. A 2xx response or a non-empty post-read status is not sufficient confirmation: the read-back must match the target repository, issue, field, and expected value. Otherwise report `RESULT_UNKNOWN`/`PARTIAL_WRITE`; Slice A does not implement this write executor.
6. Add dependencies/sub-issues only when explicitly authorized and justified.
7. Do not create a Task Manifest (Issue #4 owns it).

Create is non-idempotent. If the request times out, the connection drops, or the response is lost:

- Record `RESULT_UNKNOWN`; do not retry blindly.
- Read remote facts first: bounded search of recent issues by actor, title, and (where available) a body marker.
- If exactly one matching issue is confirmed, treat the create as `confirmed_success` and reconcile the remaining fields.
- If no match is confirmed, treat it as unresolved and stop for human confirmation. Do not create a second issue.
- If the read itself is unavailable, stop and report; do not guess.

### 11.2 Update flow

1. Re-read the issue and note `updatedAt`/body hash.
2. Validate user authorization, scope, and platform permission evidence.
3. Update only the current snapshot section or the specific field.
4. Preserve unrelated content and decision history.
5. Read back and verify.
6. On observed concurrent change, report `CONFLICT`; do not overwrite silently.
7. If the update result is unknown, re-read before any retry. If the intended change is present, report success; if absent, report failure; if the read is unavailable, report `RESULT_UNKNOWN` and stop.
8. A multi-field update may be `partial_success`; report the actual durable boundary, not a transaction claim.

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

Credential types expose different permission evidence:

| Credential type | Evidence to inspect |
|---|---|
| Classic PAT | Classic scopes, repository access, observed response |
| Fine-grained PAT | Resource permissions (Issues, Metadata, Projects), repository selection, observed response |
| GitHub App | Installation permissions, repository selection, observed response |
| Actions token | Workflow `permissions`, repository, observed response |
| OAuth | OAuth scopes, repository access, observed response |
| Unknown | Treat permission as `unknown`; do not infer from a failed write |

Rules:

- User task authorization and GitHub platform permission are both required. Neither implies the other.
- Do not treat classic PAT scopes as a universal permission model.
- Do not discover permissions by making unauthorized write probes. Use read calls, documented permissions, and the response to an already-authorized write.
- Fail before mutation when required permission or identity evidence is missing.
- Do not broaden scopes automatically.
- Distinguish `POLICY_REFUSED` (task/user authorization) from `HOST_PREVENTED`/`AUTH_MISSING` (platform permission).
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

### 12.3 Write outcome classification

| Outcome | Meaning | Required action |
|---|---|---|
| `confirmed_success` | Response and post-write read agree | Proceed; record evidence |
| `confirmed_failure` | Response or read-back proves no durable change | Report; retry only if idempotent and authorized |
| `partial_success` | Some operations applied, others did not | Report the actual durable boundary; reconcile each item |
| `unknown` | Timeout, disconnect, lost response, 5xx, or unreadable post-state | Read remote facts before any retry; stop if still unconfirmed |

An unknown result is not a failure and not a success. Non-idempotent creates are never blindly retried. Reconciliation is a bounded remote read; it is not a new idempotency framework, local write queue, or resident service.

### 12.4 Partial failure matrix

| Step | Failure | Report / recovery |
|---|---|---|
| Read | Auth/offline/rate limit/permission unknown | `AUTH_MISSING`/`OFFLINE`/`RATE_LIMITED`/`PERMISSION_UNKNOWN`; no write |
| Repository identity | ID mismatch or ambiguous remote | `IDENTITY_MISMATCH`; stop; do not retry against another target |
| Authority | Configured authority unavailable | `AUTHORITY_UNAVAILABLE`; stop writes; no automatic fallback |
| Create issue | Timeout/lost response | `RESULT_UNKNOWN`; query recent issues; no second create until confirmed |
| Status set | 403/422 | No status change; report |
| Status set + label | Status succeeds, label fails | `PARTIAL_WRITE`; re-read; retry label idempotently if authorized |
| Issue body update | Push/checkpoint succeeds, body update fails | Git checkpoint durable; recovery summary in Task Manifest (#4); Issue drift reported |
| Issue update | Timeout/lost response | `RESULT_UNKNOWN`; re-read before retry; report actual state |
| Project sync | Sync off/unmatched option | Do not write Project Status; report; use native/compatible |
| Board | Unverified | Report not verified; do not claim board |
| Multiple calls | Partial success | Report actual durable boundary; no transaction claim |

### 12.5 Recovery

- Re-read the issue, repository identity, and native state.
- Retry only idempotent operations within authorization.
- Do not create a local write queue.
- Do not force-push; do not delete the only remote recovery point.
- Do not change the lifecycle or classification authority to work around an unknown result.
- Ask a human when two writers disagree or a create result cannot be confirmed.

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

The status command and acceptance reporting must list these separately. A capability state is evidence about availability; it is not a lifecycle authority and not acceptance.

## 14. D5 bounded spike result and decision

The D5 spike was executed locally on 2026-12-13. It is experiment evidence, not production code: [spike README](../spikes/d5-tool-language/README.md) and [actual results](../spikes/d5-tool-language/results.md).

- Both POSIX shell + jq and Python 3 stdlib were implemented against identical local fixtures.
- Cases: capability report, normalized issue state, config validation, conflict/partial-write reporting, missing permission, pagination, multiple lifecycle labels, and malformed JSON.
- Seven fixture comparisons passed in three runs; malformed JSON was rejected by both.
- Observed single-run startup: shell 7–9 ms, Python 26–32 ms on the WSL2 test host.
- Implementation size: shell 219 lines, Python 369 lines. The shell version is denser and relies on jq filter fluency; the Python version names steps and exposes functions for tests.
- Decision: use **Python 3 standard library** for deterministic tools, with no third-party package or general framework. Minimum Python version: **3.10**; tested on 3.13.5. Shell is limited to thin host wrappers; do not maintain two implementations.
- Limits: one WSL2 host, small fixtures, no live GitHub API in the spike, no Windows-native run, no remote writes, no test repository.

The decision is recorded in [D5 — deterministic tool language](../decisions/d5-python-stdlib.md). It does not by itself authorize Slice B writes, installation, checkpoints, or remote write tests; D10 was later authorized and executed separately (see `../evidence/d10-20261213t143804z/matrix.md`).

## 15. Minimal vertical slice

### Slice A — read-only visibility

- Project config load/validate, including repository identity.
- Capability detection and permission evidence.
- Native state read and normalization, including unknown/conflict states.
- Read-only status command/skill.
- Board tier/capability report.
- Fact semantics report.
- Issue Contract audit/readiness, no writes.

### Slice B — authorized issue lifecycle

- Issue create with native type/status/risk/labels/dependencies.
- Issue update and snapshot maintenance.
- Status/type/field/label/dependency writes.
- Compatible-mode label setup preview and explicit creation of missing labels.
- Pre/post read, conflict detection, unknown-result reconciliation, partial-failure reporting.
- No Task Manifest, checkpoint, installation, or host adapter.

Deterministic tooling is expected to be a small Python 3 stdlib implementation per the D5 recommendation, subject to design approval. It is not a general CLI framework.

### Out of slice

- Checkpoint/handoff (#4).
- Installation (#5).
- Full engineering workflow (#3).
- Multi-host (#5).
- Test repository and remote write tests (separate authorization).

## 16. Example task records

These examples are illustrative. The headings are a recommended shape, not a completeness test; readiness is semantic. The native fields shown assume `native_status` lifecycle authority and the configured classification mode.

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

- Preview APIs may change; capability detection and unknown-state reporting are required.
- Repository board creation is UI-only; `board_verified` needs explicit confirmation.
- Issue fields/types management may require `read:user`/`user`; labels mode must remain functional without it.
- Issue metadata has no CAS; the residual race is documented.
- Projects Status sync is UI-only to enable; no independent writes.
- `gh` version drift; use explicit API calls.
- Temporary failures must not trigger authority migration; the design reports and stops rather than falling back.
- Unknown write results, especially creates, require remote-fact reconciliation and human confirmation when unresolved.
- Repository identity must come from config or an explicit flag; `origin` is not an authoritative write target.
- Permission evidence differs by credential type; classic scopes are not a universal model.
- Compatible mode needs a complete label contract and a bounded setup preview; it must not depend on the Issue #5 installer.
- D5 recommendation is Python 3 stdlib; independent review is still required before implementation.
- Config schema and transport operation names need review.
- Whether repository board or Projects is the default in a given repo is a config choice, not an automatic claim.
- Acceptance mapping is partial; Issue #2 sub-scenarios do not constitute a full A01–A28 pass.

## 18. Acceptance coverage

Issue #2 contributes local evidence toward some A01–A28 scenarios. It does not, by itself, pass them. Mock/local evidence and real GitHub platform evidence are distinct.

| Scenario | Issue #2 coverage | Status |
|---|---|---|
| A02 | Intake, readiness, read-only audit | Partial; local fixtures only |
| A07 | Issue metadata conflict, single owner, no CAS claim | Partial; checkpoint CAS is #4 |
| A09 | Board/capability levels | Partial; board verification requires observation |
| A12 | Partial failure/recovery reporting | Partial; checkpoint recovery is #4 |
| A15 | Native status automation | Partial; live platform behavior unverified |
| A16 | Native fields vs labels authority | Partial; one explicit mode, no live field writes |
| A18 | Capability detection | Partial; read-only probes only |
| A19 | Tracker text as untrusted input | Partial; threat handling described, not adversarially tested |
| A22 | Repository identity resolution | Partial; local metadata only, no live rename/fork test |
| A24 | Read-only status | Partial; local fixtures only |
| A25 | Optional Projects status sync | Optional; missing scope must not block native lifecycle; unexecuted |
| A27 | Active board claim | Partial; report only, no board claim |
| A28 | Fact semantics | Partial; local reporting only |

A07/A12/A16/A19/A22 are not fully covered by Issue #2. A25 is optional and must not block native lifecycle when Projects scope is unavailable. No mock result is claimed as real GitHub platform acceptance.

## 19. Related documents

- [Product requirements](../specs/product-requirements.md)
- [Architecture](../architecture/overview.md)
- [Acceptance](../validation/acceptance.md)
- [Decision record](../decisions/v0.2-decision-proposals.md)
- [GitHub native capabilities](../research/github-native-capabilities.md)
- [Issue #2 implementation plan](../plans/issue-2-implementation-plan.md)
- [D5 spike experiment](../spikes/d5-tool-language/README.md)
- [D5 actual results](../spikes/d5-tool-language/results.md)
- [D5 language decision](../decisions/d5-python-stdlib.md)
