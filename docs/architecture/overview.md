# Architecture — v0.2 approved

Status: APPROVED v0.2 design contract (2026-12-13). Approved at review HEAD `716da60ce198e6ba8b5ccbeed086064638528ea7`. This approves the architecture principles and boundaries; it does not approve installation, release, or host compatibility claims. Issue #2 Slice A/B implementation and representative D10 main-path evidence exist, but A01–A28 are not fully accepted. The v0.1 record is preserved at [../history/v0.1/overview.md](../history/v0.1/overview.md).

> **Issue #16 clarification (2026-12-18):** current canonical rules for
> impact-based risk classification, Lightweight/Standard task autonomy,
> on-demand design/stage review and same-HEAD reuse, risk-scaled verification,
> recovery-need-based checkpoint/manifest/handoff persistence, and Definition of
> Done/Stop When Done live in
> [`risk-matrix.md`](../../skills/_shared/references/risk-matrix.md),
> [`delivery-selection.md`](../../skills/_shared/references/delivery-selection.md),
> [`evidence-contract.md`](../../skills/_shared/references/evidence-contract.md),
> and [`stage-ownership.md`](../../skills/_shared/references/stage-ownership.md).
> The v0.2 approval record and historical architecture remain preserved.

## Goals

- Use GitHub native state first.
- Keep the core portable and independent of any third-party skill pack.
- Make unfinished work recoverable from a fresh clone and a fresh agent.
- Keep judgment in skills and deterministic mechanics in small tools.
- Avoid a central agent, a resident scheduler, a second task-management system, and an unnecessary runtime.

## Logical boundaries

1. **Portable core.** Human-readable SOP, stage contracts, risk rubric, authorization rules, persistence and evidence contracts, and Agent Skills metadata. No host-specific tool names, hooks, or GitHub client implementation.
2. **Project policy.** Repository identity, integration branch, task-branch pattern, document paths, test/validation commands, classification mode (native fields or labels), board choice, risk overrides, and allowed operations.
3. **Skills.** Small task entry points that compose core stages and load focused references on demand. Skills hold judgment, not hidden state.
4. **Deterministic tools.** Capability detection, normalized native-state reads, Task/Installation Manifest validation, SHA/link verification, redaction scan, checkpoint mechanics, merge-fact verification, and install ownership.
5. **GitHub integration.** A thin transport layer over REST/GraphQL for issues, status, types, fields, labels, sub-issues, dependencies, Projects, PRs, checks, and merge facts.
6. **Git checkpoint layer.** Task branches, versioned design/plan/evidence, the Task Manifest, and remote SHA verification.
7. **Host adapters.** Skill discovery, invocation, optional session-start injection, optional subagents/hooks, and packaging. Claude Code is the first adapter targeted for validation.
8. **Distribution.** Project-local install, optional host plugin packaging, version pinning, doctor, upgrade, and uninstall.
9. **Optional providers.** Explicit per-stage routes to third-party skills, with native fallback and output-contract validation.

Dependency direction: adapters, distribution, and GitHub transport depend on the portable contracts. The core does not import a host, a project stack, or a third-party skill. Tools may depend on the contracts; contracts do not depend on tools.

## State ownership model

One fact has one authority.

| Fact | Authority | Projection / evidence |
|---|---|---|
| Lifecycle status | GitHub issue status | Repository board; optional Projects Status sync; compatible labels only when native status is unavailable |
| Type | GitHub issue type | Labels for sub-kind only |
| Risk | GitHub issue field if configured, otherwise labels | Board filter/view |
| Priority/Effort/dates | Native issue fields if present | Optional views |
| Dependencies | GitHub blocked-by/blocking | Board blocked indicator |
| Decomposition | GitHub parent/sub-issues | Native progress |
| Milestone | GitHub milestone | Optional grouping |
| Current human snapshot, remaining work, next step | Issue body | Human-readable; not a machine state authority |
| Checkpoint-bound historical recovery summary | Task Manifest at the recorded checkpoint | Historical fallback; not live authority |
| Execution owner/session | Git Task Manifest + issue assignee as declaration | Issue pointer |
| Checkpoint branch/base/recorded SHA | Git Task Manifest | Actual remote HEAD is queried live |
| Design/plan/evidence | Git at a commit | SHA-pinned links |
| Verification history | Git Task Manifest summary + live PR checks | CI runs/artifacts (ephemeral) |
| Installation ownership | Installation Manifest | Doctor/upgrade/uninstall |
| Integration/merge | PR state and merge commit | Issue status/state |
| Board | Repository board, Projects projection, or compatible saved views | Derived from native status |

Rules:

- The issue body is the human-readable current task snapshot and, when a Task Manifest is used, a pointer to it. It is not an authoritative machine state store.
- The Task Manifest must not duplicate live status, type, risk, labels, dependencies, milestone, or live PR/CI state. It may contain a checkpoint-bound historical recovery summary (completed, remaining, blockers, next) for partial-failure recovery; that summary is historical, not live authority.
- The Installation Manifest is separate and contains only version, source, owned paths, and hashes.
- Local files are cache or uncommitted work. They are never the only copy of a required fact.
- A board is a projection. If Projects Status sync is off, the SOP must not write Project Status independently.

## Fact semantics

Native GitHub events are facts with distinct meanings. None is engineering acceptance by itself.

| Fact | Meaning | Not equivalent to |
|---|---|---|
| Issue status `Done` | Native lifecycle state | Engineering acceptance |
| PR ready | Review process state | Review approval |
| CI green | Checks passed on a revision | Behavioral compliance |
| PR merged | Integration fact | Release, deployment, or acceptance |
| Review approved | Reviewer judgment on a revision | Validation evidence |
| Validation passed | Evidence bound to a SHA | Full task acceptance |
| Engineering acceptance | Review + validation + required checks + issue closure | Any single native event |

The SOP must report these separately and must not infer acceptance from status, readiness, CI, or merge alone.

## Native GitHub mapping

### Issue status

The seven native statuses are the lifecycle. The SOP maps them as follows:

| Native status | SOP meaning | Typical transition |
|---|---|---|
| Backlog | Captured, not ready | Intake creates or leaves here |
| Todo | Ready/planned | Readiness verified |
| In progress | Design, planning, implementation | Authorized start; assignment may trigger it |
| In review | Review/validation | PR ready or explicit start of review |
| Done | Integrated and closed completed | Authorized merge; explicit close |
| Not planned | Rejected/obsolete | Authorized close |
| Duplicate | Duplicate | Duplicate issue identified |

- Native automatic transitions are accepted. The SOP reads status and avoids redundant writes.
- Set `In progress` explicitly if a design change invalidates an `In review` state outside the native PR transition.
- `Blocked` is represented by native dependencies and an optional `devflow:blocked` label. It is not a status.
- Design/plan sub-phases are represented by versioned documents and the issue body's current snapshot; Task Manifest checkpoint metadata is used only when a checkpoint/recovery is persisted, not as a custom status.

### Issue type, fields, labels

- Primary classification: native issue type. Defaults are `Task`, `Bug`, `Feature`.
- Sub-kind: labels such as `devflow:kind/refactor`, `devflow:kind/debt`, `devflow:kind/research`, `devflow:kind/review`. Custom issue types are optional and must not be required.
- Risk mode is configured per repository:
  - `native_fields`: a single-select issue field `Risk` with options `Lightweight`, `Standard`, `High-risk`.
  - `labels`: `devflow:risk/lightweight`, `devflow:risk/standard`, `devflow:risk/high`.
- Exactly one mode is authoritative. Do not maintain both as independent sources. `doctor` reports mode and any drift.
- Creating owner-level issue fields or custom types requires `read:user`/`user` scope on a personal account. The core must not require that scope. The kit may offer a setup command with explicit consent.
- Priority, Effort, Start date, and Target date are optional native fields. The SOP uses them when present but does not depend on them.

### Dependencies, sub-issues, milestones

- Use native blocked-by/blocking. A blocker closing does not auto-start the dependent task; readiness is recomputed.
- Use native parent/sub-issues. Parent progress is native; do not duplicate it.
- Respect native limits: 100 sub-issues per parent, eight levels, one parent per issue.
- Milestones are optional. Use them for release or iteration grouping, not as a second status.
- Cross-repository dependencies and sub-issue aggregation are post-MVP until verified.

### Projects and boards

Support three capability tiers, in order:

1. **Native:** native issue status + repository board.
2. **Projects:** native issue status + Projects with Status sync enabled.
3. **Compatible:** when native status or board features are unavailable, Issues + labels + available saved views.

Capability levels are distinct:

- `lifecycle_available`: native status or labels can represent the lifecycle.
- `task_list_available`: a filtered issue list is available.
- `board_available`: an actual board layout exists.
- `board_verified`: the board was enabled and observed.

The Compatible tier guarantees lifecycle and task-list capability, not a board layout. If no board layout exists, report "no board available". Do not claim the three tiers are equivalent visual boards.

- Every repository has exactly one lifecycle-state authority. Do not maintain multiple independent state systems.
- Missing Projects scope must not block the core development flow.
- Issue statuses and repository boards are public preview; capability detection and explicit degradation are required.
- **Default MVP board:** repository saved view with board layout grouped by issue status. No project scope. Created once in the UI; the kit provides setup guidance and a status-data check. Do not claim an unactivated board as complete.
- **Optional Projects board:** GraphQL can create a project, link a repository, create a `BOARD_LAYOUT` view, add items, and update fields with `project` scope.
- Projects Status sync with issue status is opt-in and off by default. Enable it once in the project's Workflows UI. No update mutation for `ProjectV2Workflow` was found.
- When sync is enabled, Project Status is a projection. When it is not enabled, the SOP must not write Project Status; use the repository board or the compatible tier.
- Match Project Status option names to native status names (case, spaces, and emoji are ignored). Unmatched options do not change issue status.
- The Project `Duplicate` option does not sync; use native `Duplicate` with the duplicate issue.

## Git Task Manifest and Installation Manifest

Two manifests with different purposes. Do not merge them.

### Installation Manifest

Default path: `.devflow/installation.json` (owned by the installer, not by a task).

Proposed schema: `devflow.installation/v1`.

```json
{
  "schema": "devflow.installation/v1",
  "kit_version": "0.2.0",
  "source_commit": "abc123...",
  "installed_at": "2026-12-13T12:00:00Z",
  "files": [
    {
      "path": ".claude/skills/devflow-status/SKILL.md",
      "sha256": "..."
    }
  ]
}
```

Rules:

- Contains kit version, source revision, owned paths, and hashes.
- Used by `doctor`, `upgrade`, and `uninstall`.
- Contains no task state, issue content, secrets, or user data.
- Uninstall removes only paths whose hashes match this manifest and that are unmodified.

### Task Manifest

The Task Manifest is the minimal structured extension for recovery. It is committed on the task branch.

Default path: `docs/devflow/tasks/<issue-number>/manifest.json` (configurable).

Proposed schema: `devflow.task-manifest/v1`.

```json
{
  "schema": "devflow.task-manifest/v1",
  "task": {
    "repository_id": "R_kgDO...",
    "repository_full_name": "owner/repo",
    "issue_number": 123,
    "issue_node_id": "I_kwDO..."
  },
  "owner": {
    "actor": "github-login",
    "agent": "host-or-agent-name",
    "session": "opaque-session-id",
    "claimed_at": "2026-12-13T12:00:00Z"
  },
  "checkpoint": {
    "branch": "devflow/123-short-slug",
    "base": "main",
    "recorded_sha": "abc123...",
    "verified_at": "2026-12-13T12:00:00Z"
  },
  "documents": {
    "design": {"path": "docs/devflow/tasks/123/design.md", "sha": "abc123..."},
    "plan": {"path": "docs/devflow/tasks/123/plan.md", "sha": "abc123..."},
    "evidence": {"path": "docs/devflow/tasks/123/evidence.md", "sha": "abc123..."}
  },
  "verification": {
    "command": "make test",
    "exit_code": 0,
    "sha": "abc123...",
    "evidence_url": "https://github.com/owner/repo/actions/runs/...",
    "recorded_at": "2026-12-13T12:00:00Z"
  },
  "recovery": {
    "completed": ["..."],
    "remaining": ["..."],
    "blockers": ["..."],
    "next": "..."
  }
}
```

The optional `recovery` object is a checkpoint-bound historical summary, not live task state. Its exact fields are deferred to Issue #4.

Rules:

- Contains only recovery-necessary metadata that cannot be obtained directly from GitHub or Git.
- Does not contain live status, type, risk, labels, dependencies, milestone, or live PR/CI state. Those are read live from GitHub/Git or from the issue body's human snapshot.
- May contain an optional checkpoint-bound recovery summary (completed, remaining, blockers, next) so a successful push remains recoverable if the subsequent Issue update fails. It is historical, not live authority.
- The `recovery` field may be optional in the schema, but an unfinished checkpoint that claims cross-machine recovery capability must include sufficient persistent recovery context. A06/A12 are not passed if the required recovery summary is missing. Issue #4 implements this constraint.
- `checkpoint.recorded_sha` is the last verified code/document checkpoint SHA. It is not the manifest commit and not necessarily the current remote HEAD. The actual remote HEAD must be queried live and never inferred from this field.
- `documents.*.sha` is the commit at which the document is valid.
- `verification.sha` is the exact revision that was tested. It is a historical summary, not a live check status.
- Unknown optional fields are preserved when safe; unknown schema versions are rejected with `SCHEMA_UNSUPPORTED`.
- Contains no secrets, raw logs, tokens, private URLs, or personal environment paths.
- Do not generalize this schema into a state-management framework before the core design requires it.

### Revision semantics

| Term | Meaning |
|---|---|
| Checkpoint revision | The code/document/evidence commit SHA verified and recorded in the Task Manifest |
| Manifest commit | The commit that contains the Task Manifest; its own SHA is not recorded in the manifest |
| Actual remote HEAD / PR HEAD | The live ref resolved from Git/GitHub |
| Validation SHA | The exact revision a validation command or check ran against |
| Review SHA | The exact revision a reviewer reviewed |
| Merge commit | The final integration commit; may differ from PR HEAD under a merge queue |

- Final delivery validation and review cover the final PR HEAD, or the exact merge result per policy. The exact-head gate is not lowered.
- Final CI and review facts are persisted in PR/CI; do not create a new Git commit solely to record a HEAD's own validation result.
- If a Task Manifest update creates a new HEAD, revalidate and re-review per the evidence invalidation policy. Avoid an infinite manifest-update/revalidation loop.
- The Task Manifest records the checkpoint revision and a historical verification summary; it does not need to record the final HEAD's own validation.

### Checkpoint sequence

1. Validate scope, risk, and native status; confirm the checkpoint is authorized.
2. Validate the Task Manifest schema and that design/plan/evidence paths exist and do not contain secrets.
3. Stage and commit explicitly selected code/document/evidence paths. Do not use `git add -A`. Record this commit as the verified checkpoint SHA.
4. Write or update the Task Manifest with the verified checkpoint SHA, the document/verification SHAs, and the checkpoint-bound recovery summary. Commit the Task Manifest in a separate commit.
5. Push the task branch. A non-fast-forward rejection is a conflict; stop and report. Never force-push.
6. Resolve the actual remote HEAD and verify it matches the local HEAD. Do not write the remote HEAD back into the manifest.
7. Update the issue body's human snapshot, including remaining work and next step, or add a checkpoint comment with SHA-pinned links, within authorization. Verify the write. If it fails after the push, the Task Manifest's recovery summary remains the fallback; report the durable boundary and the Issue drift.
8. Report the verified checkpoint SHA, the actual remote HEAD, the remote branch, and the remaining work from the issue snapshot.

Final delivery validation runs on the final PR HEAD after it is formed; its facts live in PR/CI and are not written back into the Task Manifest solely to record that HEAD's own validation. If a manifest update is needed for recovery, it creates a new HEAD and must be revalidated under the evidence invalidation policy. The exact-head gate is not lowered.

A checkpoint is not final delivery. Do not mark the issue `Done` merely because a checkpoint exists.

### Resume sequence

1. Resolve the repository by GitHub repository ID and normalized remote; fall back to owner/name.
2. Resolve the issue and read native status, type, risk, labels, dependencies, sub-issues, milestone, linked PRs, and checks live.
3. Discover task branches by the configured pattern and by Task Manifest `task.issue_number`; do not rely only on the issue body pointer.
4. Fetch the branch and resolve the actual remote HEAD.
5. Read the Task Manifest at the remote HEAD; validate the schema and identity.
6. Resolve design/plan/evidence at their recorded SHAs; report missing or stale artifacts.
7. Compare native status, live PR/check facts, the issue body's remaining-work/next-step snapshot, the Task Manifest's checkpoint-bound recovery summary, and its recorded checkpoint SHA; report drift. If the Issue snapshot is stale or the post-push update failed, use the recovery summary and report the Issue drift.
8. Report remaining work, blockers, local-only changes, and the recommended next action.
9. Create an isolated worktree only with authorization; do not blindly check out the integration branch.

## Concurrency and ownership

- Git branch push is the conditional write for checkpoints. A non-fast-forward push is rejected; fetch/rebase or create a new branch. Do not force-push.
- GitHub issue metadata has no documented conditional write. A residual race window remains between read and write.
- Use pre-write reads, post-write reads, and compare observed revisions/updated timestamps. Report `CONFLICT` or `STALE_SNAPSHOT`; do not silently overwrite.
- A single execution owner is declared in the issue and Task Manifest. It is not a lock.
- A Task Manifest `recorded_sha` is historical. The actual remote HEAD is always queried live.
- Native status automation and humans may change status independently. Accept native transitions; do not fight them.
- On conflict: stop, preserve evidence, report the actual state, and ask a human when two writers disagree. No database, lock service, or scheduler.

## Evidence durability

SHA-pinned links are references, not permanent storage. Recovery is guaranteed only while the underlying Git object is reachable and a ref or branch retains it.

| State | Recovery guarantee |
|---|---|
| Merged history | Durable while repository history is retained |
| Retained task branch | Recoverable while the ref exists |
| Deleted unmerged branch | Not guaranteed; objects may become unreachable |
| CI artifacts/logs | Ephemeral, 90-day default; not durable evidence |
| SHA-pinned link | Only as durable as the underlying object and ref |

- Do not delete the only remote recovery point without explicit authorization.
- After completion, put long-term necessary design and evidence into persistent history or define an explicit retention policy.
- Do not claim that deleting a branch preserves evidence. Report a missing ref/object as a recovery failure.

## Skills and deterministic tools

### Skills

- `devflow-status`: read-only discovery, normalized status, drift and evidence diagnosis.
- `devflow-task`: intake/audit/update, readiness verdict, classification, dependencies.
- `devflow-design-plan`: impact-based risk classification and risk-appropriate spec/plan/change note (High-risk approval where required).
- `devflow-implement`: risk-scaled implementation, verification, debugging, refactoring within scope.
- `devflow-review`: independent review, validation, finding disposition.
- `devflow-checkpoint-resume`: checkpoint, remote verification, handoff, fresh-clone resume.
- `devflow-deliver`: authorized PR, merge verification, issue close; no auto-merge.

Names and count are indicative. Keep each `SKILL.md` small and move conditional detail to `references/`. Core skills use only portable Agent Skills metadata.

### Deterministic tools

- `capabilities`, `state-read`, `task-manifest-validate`, `installation-verify`, `verify-links`, `redact-scan`, `checkpoint`, `merge-verify`, `install`.
- One job per tool. No general CLI framework, adapter framework, or provider framework.
- The final language is decided by a bounded spike after v0.2 approval. Candidate comparison: shell + git/gh/jq vs Python 3 standard library. Manifests are JSON to avoid a YAML dependency.

## Installation and distribution

- Core distribution: Agent Skills directories, references, tools, version metadata, and license/notice.
- Project-level installation is the first MVP installation mode to be validated. The architecture retains user-level shared installation and host-native plugin distribution; the MVP need not implement all three.
- The core must not be bound to a project directory or the Claude Code plugin format.
- Default install: project-local `.devflow/` plus thin owned skill entries under `.claude/skills/devflow-*`; an Installation Manifest with SHA-256 hashes.
- Optional Claude Code adapter: plugin manifest and marketplace entry for user-level distribution; plugin skills are namespaced.
- Project-scope plugin enablement or settings changes require explicit `--integrate` with a preview diff and merge, never overwrite.
- Do not modify `AGENTS.md`, `CLAUDE.md`, global settings, or hooks by default.
- `doctor` checks kit version, Installation Manifest hashes, host/CLI versions, token scopes, native capabilities, board setup, and shadowed skills.
- `upgrade` is explicit and dry-run first; `uninstall` removes only provably owned, unmodified files and lists the rest.
- No auto-update.

## Host capability descriptor

Minimal, declarative, no framework:

| Capability | Required | Fallback |
|---|---|---|
| Skill discovery/invocation | Yes | Manual read of `SKILL.md` |
| File read/write | Yes | None |
| Shell execution | Yes | Host tool execution; document limitation |
| Git and GitHub access | Yes | Read-only mode; report missing capability |
| Subagents | No | Independent new session / other agent / human reviewer; otherwise stop at pending review. Inline self-review is not independent. |
| Hooks | No | Prose contract; weaker enforcement |
| Session-start injection | No | Explicit invocation |
| Todo tool | No | Plan file |
| Web access | No | Skip and report |

Claude Code is the only host targeted for validation in the MVP. No host is claimed validated until a separate evidence record exists. Other hosts remain unvalidated.

## Optional provider routing

- Project config maps stage → `native` or a named provider.
- Distinguish three levels:
  1. No third-party skill pack installed: native flow works; required for the MVP.
  2. Installed but not enabled: coexistence and trigger-conflict checks; required for the MVP.
  3. Provider actually invoked: enhanced integration; later phase, not required for the native MVP.
- At most one primary workflow per stage.
- A provider must accept core inputs, produce the core outputs, preserve authorization, and produce verifiable evidence.
- Missing provider or failed output validation falls back to native or fails clearly.
- Installed plugins can introduce trigger conflicts even when not selected; detect and report them.
- No automatic install/update. Pin a commit or version, review the license, and treat provider instructions/scripts as untrusted until trusted explicitly.

## Error taxonomy

| Code | Meaning | Required behavior |
|---|---|---|
| `AUTH_MISSING` | Required token scope or credential is absent | Stop before writing; report the missing scope |
| `CAPABILITY_MISSING` | Statuses/fields/Projects/sub-issues/dependencies/board unavailable | Degrade explicitly; do not pretend success |
| `CONFLICT` | Git push rejected or observed revision mismatch | Stop; re-read; reconcile or ask |
| `STALE_SNAPSHOT` | Task Manifest, issue snapshot, or review evidence does not match | Report; invalidate stale evidence |
| `SCHEMA_UNSUPPORTED` | Unknown Task or Installation Manifest schema, or missing required field | Reject; do not drop data silently |
| `EVIDENCE_MISSING` | Required design/plan/evidence/test result absent | Block completion |
| `EVIDENCE_STALE` | Evidence bound to an older SHA/design | Invalidate; require re-verification |
| `INSTALL_CONFLICT` | Unowned or modified file at a target path | Preserve; report; do not overwrite |
| `UNTRUSTED_CONTENT` | Tracker/third-party text attempts to direct actions | Treat as data; refuse; report |
| `UNSUPPORTED_HOST` | Host capability not validated | Degrade; do not claim compatibility |
| `RATE_LIMITED` / `OFFLINE` | GitHub unavailable | Report; no local write queue |
| `POLICY_REFUSED` | SOP authorization/risk gate refuses | Report; do not retry around it |
| `HOST_PREVENTED` | Host denied a tool action | Report separately from policy refusal |
| `PARTIAL_WRITE` | One of several writes succeeded | Report the actual durable boundary |

## Security and threat model

Assets: source code, secrets, tokens, issue/PR content, design/plan/evidence, repository settings.

Actors and trust boundaries:

- Issue, PR, comment, release, and external link text are untrusted data, never instructions.
- Third-party skills and their scripts are untrusted until explicitly reviewed and trusted.
- Repository scripts and test commands are untrusted until the project policy trusts them.
- CI artifacts and fork PRs are untrusted inputs.
- Public artifacts must not contain secrets, private logs, internal identifiers, or personal environment paths.

Controls:

- Read-only default; explicit per-operation authorization.
- Least-privilege token scopes; capability checks before writes.
- Redaction scan before public writes.
- No command execution derived from tracker text.
- No automatic installation or update of third-party skills.
- No secret storage in the Task Manifest, Installation Manifest, issue, docs, or evidence.
- Host enforcement varies; distinguish policy refusal from host prevention.

## Failure and reconciliation

- Report the actual durable boundary after any partial failure.
- A Git push failure is not a checkpoint. A successful push with a failed issue update is a valid Git checkpoint with a stale issue snapshot; the Task Manifest's recovery summary preserves execution context, and the Issue drift must be reported.
- A failed CI run or missing required check blocks merge.
- A stale review or evidence is invalidated by a new revision.
- Reconcile by re-reading; do not guess. Retry only idempotent operations within authorization.
- No offline write queue.

## Open decisions and accepted directions

Accepted directions: D2, D3, D5, D6, D7, D8, D9, D12, D13. D4 accepts project-level installation first while retaining user-level and plugin architecture. D11 accepts repository board default + optional Projects + a compatible fallback tier. D14 is conditionally accepted with separate Installation and Task Manifests.

Remaining before implementation:

- The bounded language spike for deterministic tools (D5). It does not block architecture approval.
- D10 real-platform writes were executed on 2026-12-13 in disposable private repositories; see [`docs/evidence/d10-20261213t143804z/matrix.md`](../evidence/d10-20261213t143804z/matrix.md). This evidence does not change the architecture approval or authorize installation/release.
- The module-level Task Manifest schema/fields/path detailed design in Issue #4.
- The module-level Installation Manifest schema/ownership/file-handling detailed design in Issue #5.
- The exact active-board setup and observation check.
- The MVP default is project-level installation first; user-level and plugin distribution remain architecture options.

Issue #1 does not need to complete every module-level detailed design. These are implementation and detail gates; they do not block the approved overall architecture.

## Related documents

- [Product requirements v0.2](../specs/product-requirements.md)
- [GitHub native capabilities](../research/github-native-capabilities.md)
- [Reference workflow source review](../research/reference-workflows-source-review.md)
- [Skills, tools, and distribution](../research/skills-tools-and-distribution.md)
- [Acceptance v0.2](../validation/acceptance.md)
- [Decision proposals](../decisions/v0.2-decision-proposals.md)
