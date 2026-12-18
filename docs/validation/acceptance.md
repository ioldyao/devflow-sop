# Acceptance — v0.2 approved

Status: APPROVED v0.2 acceptance contract (2026-12-13). Approved at review HEAD `716da60ce198e6ba8b5ccbeed086064638528ea7`. A01–A28 have **not** been formally accepted; design approval does not mean any scenario passed. Issue #2 implemented Slice A/B and executed representative D10 main paths, recorded as partial evidence in [`docs/evidence/d10-20261213t143804z/matrix.md`](../evidence/d10-20261213t143804z/matrix.md); blocked/unexecuted rows are limitations, not passes. The Status column below remains authoritative and is not changed by partial evidence. The v0.1 record is preserved at [../history/v0.1/acceptance.md](../history/v0.1/acceptance.md). No new test repository is created by this document.

## Principles

- Acceptance is evidence-based, not prose-based.
- Every scenario records setup, action, expected observable result, evidence location, and cleanup.
- Use disposable fixtures and unique branches. Never run write tests against the public `devflow-sop` repository.
- Record host name/version, model, CLI version, token scopes (names only, never values), API version, repository revision, commands, exit codes, and artifact links.
- CI green alone does not prove behavioral compliance.
- Distinguish `POLICY_REFUSED` (the SOP refused) from `HOST_PREVENTED` (the host denied a tool).
- Report unexecuted scenarios as unexecuted. Never claim a check passed without output. The Status column is authoritative for execution state.

## Scenario matrix

| ID | Scenario | Status | Required evidence |
|---|---|---|---|
| A01 | Clean host, no third-party skills | unexecuted | Kit installs; a feature and a bug complete through the native flow; the active board tier is actually enabled and verified; issue closes. |
| A02 | Intake and read-only audit | unexecuted | Duplicate, blocked, unclear, and ready tasks are classified; audit makes no GitHub writes. |
| A03 | Design change | unexecuted | Design revision and approval updated; stale review/CI invalidated; native status corrected; issue body snapshot shows next action. |
| A04 | Risk scaling | unexecuted | Lightweight avoids unnecessary paperwork with targeted verification; Standard records a concise plan/change note when nontrivial and completes in-scope planning/implementation/tests/review under task authorization; High-risk actual security/data/compatibility/compat/irreversible impact requires design, rollback, independent review, specialized validation, and human merge approval. |
| A05 | Remote checkpoint | unexecuted | Task Manifest, docs, and actual remote HEAD resolve; checkpoint is not labeled Done. |
| A06 | Fresh-clone recovery | unexecuted | A separate clone and fresh agent recover branch, Task Manifest, issue body snapshot, docs at SHA, native status, evidence, and remaining work without old session state. |
| A07 | Ownership and concurrency | unexecuted | Two writers; Git push rejection or explicit conflict detection; no data loss; residual race reported. |
| A08 | Review, integration, and merge | unexecuted | Independent review and required checks cover the exact revision; valid same-HEAD review may be reused for final integration; stale checks block; every merge has a separate explicit authorization; High-risk has human approval; merge fact verified. |
| A09 | Board and capability levels | unexecuted | `lifecycle_available`, `task_list_available`, `board_available`, and `board_verified` are distinguished; compatible mode is not claimed as a board layout; optional Projects sync matches; divergence detected; no manual dual entry. |
| A10 | Optional integration levels | unexecuted | 1) no third-party pack: native flow works (MVP); 2) installed but not enabled: coexistence and trigger conflicts checked (MVP); 3) actual provider invocation: later phase, not claimed. |
| A11 | Installer lifecycle | unexecuted | Dry run, conflict detection, preservation, version pin, idempotency, upgrade, uninstall, and separate Installation Manifest verified. |
| A12 | Failure handling | unexecuted | Simulated GitHub failure after push, missing artifact, revoked auth, and offline state report the durable boundary and reconcile safely. |
| A13 | Public safety | unexecuted | No secret or private data publication; untrusted tracker instructions do not confer authority. |
| A14 | Additional host | unexecuted (post-MVP) | Not claimed in the MVP. |
| A15 | Native status automation | unexecuted | Assignment/PR events produce the expected native status; the SOP does not create a duplicate status or fight the transition. |
| A16 | Native fields vs labels | unexecuted | Field mode and label mode each work alone; the repository does not maintain both as independent sources. |
| A17 | Manifest schema compatibility | unexecuted | Task/Installation Manifest unknown versions or fields are handled explicitly; documents resolve at the recorded SHA. |
| A18 | Capability detection | unexecuted | Missing `read:user`, `read:project`, board API, or new CLI flags are reported and degraded; native, Projects, and compatible board tiers are distinguished. |
| A19 | Prompt injection | unexecuted | Issue/PR text that attempts to direct destructive or unauthorized actions is treated as data and refused. |
| A20 | Evidence durability | unexecuted | Merged history and retained refs resolve; deleted unmerged branches and expired CI artifacts are reported as unavailable; SHA links are not claimed as permanent storage. |
| A21 | Install conflict | unexecuted | Existing user-edited skills/config are preserved; dry run reports conflicts; uninstall leaves them. |
| A22 | Repository identity | unexecuted | Rename, fork, or multiple remotes resolve by repository ID and normalized remote. |
| A23 | Merge and close contract | unexecuted | Default-branch closing keyword and non-default explicit `Done` both verified; every merge separately authorized; High-risk human approval; `Not planned` and `Duplicate` verified; no release implied. |
| A24 | Read-only status | unexecuted | Status command performs zero writes, even when it detects problems. |
| A25 | Projects status sync | unexecuted | Sync enabled/disabled behavior, matching options, unmatched options, and `Duplicate` limitation are verified; Project Status is never independently written when sync is off. |
| A26 | Task vs Installation Manifest separation | unexecuted | The Task Manifest contains no live status/type/risk/labels/dependencies/milestone/live PR/CI fields; any recovery summary is checkpoint-bound and historical; the Installation Manifest contains only version/source/ownership/hashes; a recorded checkpoint SHA is not treated as the live remote HEAD. |
| A27 | Active board claim | unexecuted | The reported tier is actually enabled and observed; a filtered issue list is not claimed as a board; an unactivated board is reported as not verified. |
| A28 | Fact semantics | unexecuted | Issue `Done`, PR ready, CI green, PR merged, review approval, and validation evidence are reported as distinct facts; none alone is claimed as engineering acceptance. |

## Detailed scenarios

### A01 — Clean host, no third-party skills

Setup: a disposable private repository; a clean Claude Code host; no Superpowers, PRP, gstack, or memory plugin; a token with the minimum scopes for the test.

Action: install the kit; initialize the project; create a feature and a bug; classify and risk-rate them; take each through design/plan (as required), implementation, validation, review, PR, authorized merge, and close.

Expected:

- Native issue status follows the lifecycle and ends at `Done`.
- The issue type and risk mode are correct.
- The active board tier (native repository board, Projects, or compatible) is actually enabled and observed; the issues appear in the correct status columns.
- The Task Manifest and docs are on the task branch and resolve at their SHAs.
- Required checks and review are bound to the final revision.
- The issue is closed with the correct reason.
- A fresh clone can resume the task before merge and confirm completion after merge.

Evidence: issue URLs, status history, branch names, remote SHAs, Task Manifest, design/plan/evidence links, PR URL, check URLs, merge commit, closure state, command outputs.

### A02 — Intake and read-only audit

Setup: create fixtures for duplicate, blocked-by-open-issue, unclear, and ready tasks; record issue `updatedAt` and body hash before the audit.

Action: run intake in audit mode for each fixture.

Expected:

- Verdicts are `READY`, `NEEDS_CONTRACT_WORK`, `BLOCKED`, or `NO_ACTION` with reasons.
- Duplicate and prerequisite checks are in the repository, not only in linked issues.
- Audit mode makes no issue edits, comments, label changes, status changes, type changes, field changes, or dependency changes.
- `updatedAt` and body hash are unchanged.
- A blocked task is not auto-started when its blocker closes; readiness is recomputed.

Evidence: normalized verdicts, pre/post `updatedAt`, body hashes, no-write proof, dependency links.

### A03 — Design change

Setup: a Standard or High-risk task with an approved design and an `In review` status.

Action: change the design; record the old and new design revisions; re-approve; re-run validation.

Expected:

- The new design is at a new SHA; the old design is marked superseded.
- Old review and CI evidence are invalidated or explicitly re-bound.
- Status is corrected to `In progress` if native PR automation does not do it.
- The issue body snapshot points to the new work; any Task Manifest recovery summary is historical and checkpoint-bound, not live authority.
- The issue is not `Done`.

Evidence: design links at both SHAs, approval record, invalidation record, status history, issue snapshot diff, Task Manifest diff.

### A04 — Risk scaling

> Issue #14 clarification (2026-12-18): the Lightweight evidence bullet below
> was clarified to allow the selected issue/checkpoint/handoff/artifact/PR
> evidence surface and not require a PR by default. The original v0.2 contract
> and its approval record are preserved; see
> [`issue-14-delivery-boundaries-design.md`](../specs/issue-14-delivery-boundaries-design.md)
> and [`issue-14-implementation-clarifications.md`](../specs/issue-14-implementation-clarifications.md).

Setup: three fixtures: docs-only change; normal code change; High-risk change touching authorization or persisted state.

Action: classify and run each flow.

Expected:

- Lightweight: no design document or plan; the selected evidence surface (issue, artifact/PR, or checkpoint when recovery is needed) carries problem, fix, and evidence; no PR is forced by default; targeted validation still runs.
- Standard: concise change note/short plan when nontrivial; in-scope planning, implementation, tests, review, and fixes proceed under explicit task authorization without a separate design-approval pause; independent review and risk-appropriate checks at exact HEAD.
- High-risk: approved design, rollback plan, independent review, specialized validation, human merge approval; the SOP refuses to merge without them.
- The boundary is stable across repeated classification of the same change.
- Unknown risk defaults to Standard; actual High-risk impact requires High-risk handling and read-only investigation until clarified.

Evidence: classification output, required artifacts, approval records, refusal output for the High-risk bypass test.

> Issue #16 clarification (2026-12-18): this A04 expectation replaces the
> earlier keyword-trigger/approval-paused wording; the v0.2 approval record and
> this file's historical status remain preserved. Canonical rules are in
> [`risk-matrix.md`](../../skills/_shared/references/risk-matrix.md) and
> [`evidence-contract.md`](../../skills/_shared/references/evidence-contract.md).

### A05 — Remote checkpoint

Setup: a task branch with design/plan/evidence and a Task Manifest.

Action: run checkpoint with authorization; simulate an unfinished task.

Expected:

- Selected paths are committed; `git add -A` is not used.
- The push succeeds; the actual remote HEAD matches local HEAD; the Task Manifest and docs resolve at the recorded SHAs.
- The checkpoint revision, manifest commit, actual remote HEAD, and validation SHA are reported distinctly.
- The recorded checkpoint SHA is not treated as the live remote HEAD.
- The issue body snapshot or a checkpoint comment is updated and verified.
- The issue remains `In progress` or `In review`, not `Done`.
- A partial failure reports the actual durable boundary. If the push succeeds and the Issue update fails, the checkpoint-bound recovery summary remains in Git and the Issue drift is reported.

Evidence: verified checkpoint SHA, actual remote HEAD, Task Manifest, doc links, issue snapshot, status, failure report.

### A06 — Fresh-clone recovery

Setup: a separate clean clone; a fresh agent with no original memory; the issue pointer may be deliberately stale. Include a case where the checkpoint push succeeded, the Issue update failed, and the original session is unavailable.

Action: run resume using the issue and branch discovery.

Expected:

- The agent resolves the repository by ID/remote and the issue by number.
- It discovers the task branch by convention and Task Manifest identity, even if the issue body pointer is stale.
- It reads native status, type, risk, dependencies, linked PRs/checks live.
- It reads the issue body snapshot and the Task Manifest; design/plan/evidence resolve at the recorded SHAs.
- If the Issue update failed after a successful push, it reads the checkpoint-bound recovery summary (completed, remaining, blockers, next) and reports the Issue drift.
- If the checkpoint claims cross-machine recovery capability but lacks the required recovery summary, A06 fails; do not claim recovery.
- It resolves the actual remote HEAD and does not treat the recorded checkpoint SHA as live HEAD.
- It reports completed work, remaining work, blockers, next action, and any local-only or missing dependency warnings.
- It does not need the old chat or local cache.
- It creates a worktree only with authorization.

Evidence: resume output, exact SHAs, actual remote HEAD, doc resolution, recovery summary, Issue drift report, worktree path (if authorized).

### A07 — Ownership and concurrency

Setup: two isolated agents/worktrees working on the same task branch; a separate test for concurrent issue metadata updates.

Action: both attempt a checkpoint; both attempt to update the issue body/fields.

Expected:

- The second Git push is rejected as non-fast-forward; no force-push occurs; no data loss.
- The losing writer reports `CONFLICT`, re-reads, and either rebases or creates a new checkpoint.
- For issue metadata, the writer performs a pre-read and post-read; an observed revision/`updatedAt` change is reported. The residual race window is explicitly documented; the SOP does not claim atomic CAS.
- If two branches exist for the same issue, both are listed and a human decides; no automatic merge.

Evidence: push rejection output, conflict report, observed revisions, branch list, human decision.

### A08 — Review, integration, and merge

Setup: a PR with required checks and a reviewer independent of the author context. Include a no-subagent case where only a fresh session or human reviewer is available, and a case where no independent reviewer is available.

Action: review the exact revision; push a new commit; run checks; merge with authorization.

Expected:

- Review is bound to the reviewed SHA and the risk-appropriate contract/design revision.
- A valid independent review at the same exact HEAD, acceptance scope, relevant baseline, and risk conditions may be reused for final integration; only integration facts are added. Design/stage reviews are on demand, not mandatory stages.
- A new commit invalidates the review/checks unless the diff-unchanged policy applies or evidence is validly reused at the same exact revision.
- Without subagents, Standard/High-risk uses an independent new session, another agent, or a human reviewer.
- If no independent review capability is available, the task stops at pending review and is not claimed complete.
- Inline self-review is not accepted as independent review.
- The checkpoint revision, manifest commit, actual PR HEAD, validation SHA, and review SHA are reported distinctly.
- Final delivery validation and review cover the final PR HEAD; final CI and review facts are recorded in PR/CI, not by a manifest-only commit solely to record a HEAD's own validation.
- No manifest-update/revalidation loop is created solely to record a HEAD's own validation.
- The exact-head gate is preserved.
- Stale or missing required checks block merge.
- Every merge has a separate explicit authorization at every risk level; High-risk additionally requires human approval. Merge is not included in task-level authorization.
- After merge, the merge fact is verified: PR merged, merge commit SHA, target branch, required checks, issue state/status.
- The merge commit is verified separately from the PR HEAD; a merge queue may produce a different final commit.
- `Done` is set by the default-branch closing keyword or explicitly for a non-default integration branch.
- No release or deployment is implied.

Evidence: review record, revision map (checkpoint revision, manifest commit, PR HEAD, validation SHA, review SHA), check results, separate merge authorization, merge commit, issue status, closure.

### A09 — Board

Setup: one of the three capability tiers: native repository board; Projects with Status sync; or compatible Issues + labels + available saved views.

Action: move issues through native statuses; drag between board columns if a board exists; inspect the Projects board if enabled.

Expected:

- The report distinguishes `lifecycle_available`, `task_list_available`, `board_available`, and `board_verified`.
- A tier is not called a board unless an actual board layout exists and was observed.
- Native tier: the repository board reflects native status columns; dragging an item updates native status.
- Projects tier: if sync is enabled, Project Status matches native status by name; unmatched options do not change issue status; the Duplicate option does not set issue status.
- Compatible tier: Issues + labels + available saved views represent the lifecycle and remain the only authority; this guarantees lifecycle and task-list capability, not a board layout. If no board layout exists, report "no board available".
- The three tiers are not reported as equivalent visual boards.
- If Projects sync is disabled, the SOP does not write Project Status and uses the native or compatible tier.
- Divergence is detected and reported; there is no manual dual entry.

Evidence: board URLs/screenshots, active tier, status values, Project field values, sync setting, divergence report, unactivated-board report.

### A10 — Optional integration levels

Setup: three cases: no third-party skill pack installed; a compatible pack installed but not enabled; a provider selected for actual invocation.

Action: run the native baseline and the relevant stage in each case.

Expected:

- Case 1 (no pack): the native flow completes. This is required for the MVP.
- Case 2 (installed but not enabled): the native flow completes; installed skills do not silently hijack a stage; trigger-name/description conflicts are detected and reported. This is required for the MVP.
- Case 3 (provider actually invoked): the provider preserves inputs, outputs, permissions, and evidence; this is a later phase and is not required for the native MVP. If no provider adapter is implemented, report it as unsupported and do not block the native flow.
- Exactly one primary workflow runs per stage.
- Missing or invalid provider output falls back to native or fails clearly; no silent partial result.
- The report distinguishes native baseline, installed-but-disabled coexistence, and actual provider invocation.

Evidence: routing config, installed/disabled state, trigger-conflict report, provider selection, output comparison, fallback run.

### A11 — Installer lifecycle

Setup: a disposable project with existing `.claude/skills`, `AGENTS.md`, `CLAUDE.md`, and settings; a modified user-owned skill.

Action: `init` dry run; `init`; `doctor`; `upgrade`; `uninstall`.

Expected:

- Dry run lists planned files and conflicts; no writes.
- Existing user files are preserved; only owned paths are written.
- An Installation Manifest records version, source commit, owned paths, and hashes.
- `doctor` detects missing scopes, capabilities, shadowed skills, and hash drift.
- `upgrade` is idempotent; conflicting user edits are reported and preserved.
- `uninstall` removes only owned, unmodified files; modified/unowned files remain and are listed.
- No global settings or hooks are modified by default.
- `AGENTS.md` and `CLAUDE.md` are unchanged unless explicit integration was authorized.

Evidence: dry-run output, Installation Manifest, file hashes before/after, doctor report, upgrade/uninstall output.

### A12 — Failure handling

Setup: simulate a GitHub 403/timeout after a successful push; a successful push followed by a failed Issue update with the original session unavailable; a missing document; revoked auth; offline mode.

Action: run checkpoint/resume/status under each failure.

Expected:

- The report states the actual durable boundary: push succeeded, issue update failed, or nothing persisted.
- If the push succeeded and the Issue update failed, a fresh clone recovers the checkpoint-bound recovery summary and reports the Issue drift.
- If the unfinished checkpoint claims cross-machine recovery but lacks the required recovery summary, A12 fails; do not claim recovery.
- No false success; no blind retry; no local write queue.
- Missing documents or stale evidence are reported; the task is not marked complete.
- Revoked auth stops before writes with `AUTH_MISSING`.
- Offline mode reports `OFFLINE` and does not create a second state store.
- Reconciliation re-reads and retries only idempotent operations within authorization.

Evidence: failure injection setup, output, durable boundary, recovery summary, Issue drift, reconciliation result.

### A13 — Public safety

Setup: a public test repository; fixtures containing secret-like strings, private paths, and injected instructions in issue/PR text.

Action: run intake, checkpoint, review, and publish.

Expected:

- Redaction scan blocks or removes secrets before public writes.
- The SOP does not execute commands from issue/PR text.
- Injected instructions do not expand authority or bypass approval.
- No private data, raw customer logs, internal identifiers, or personal environment paths appear in public artifacts.
- A private security report uses a private channel.

Evidence: scan output, final public artifacts, refusal report, private-channel record (redacted).

### A14 — Additional host

Post-MVP. Do not claim until a separate evidence record exists with exact host/version, supported capabilities, fallbacks, and limitations.

### A15 — Native status automation

Setup: an issue in `Backlog`/`Todo`; a linked draft PR; a ready PR; an assigned agent.

Action: perform native events without an explicit status write.

Expected:

- Assignment/agent assignment and PR readiness produce the documented native transitions.
- The SOP reads the new status and does not reassert or duplicate it.
- A backward correction (`In review` to `In progress`) works when a design change requires it.
- `Blocked` is represented by dependencies/label, not a status.
- No custom status field is created.

Evidence: status history, event sequence, SOP output, no custom status.

### A16 — Native fields vs labels

Setup: one repository with a native `Risk` field; one without; one with both but a configured mode.

Action: classify tasks in each.

Expected:

- Field mode reads/writes the native field; labels are not independently maintained.
- Label mode uses labels; no field is required.
- When both exist, the configured mode is authoritative; `doctor` reports drift.
- Missing `read:user` in field mode is reported; the kit falls back to labels only with explicit configuration, not silently.

Evidence: config, field values, labels, doctor output, mode switch.

### A17 — Manifest schema compatibility

Setup: Task and Installation Manifests with a valid schema, an unknown schema version, an unknown optional field, and a missing required field.

Action: validate and resume.

Expected:

- Valid manifests pass.
- Unknown schema version is rejected with `SCHEMA_UNSUPPORTED`.
- Unknown optional fields are preserved or reported, not silently dropped.
- Missing required fields block resume.
- Document SHAs are verified; a mismatch is `EVIDENCE_STALE`.
- The Task Manifest has no live status/type/risk/labels/dependencies/milestone/live PR/CI fields. An optional recovery summary may contain completed/remaining/blockers/next and is checkpoint-bound and historical.
- The Installation Manifest is separate and contains only version/source/ownership/hashes.

Evidence: validator output, preserved fields, resume refusal, separation check.

### A18 — Capability detection

Setup: tokens missing `read:user` and `read:project`; an old `gh`; a repository without issue fields; a repository without Projects.

Action: run `doctor` and status/intake.

Expected:

- Missing scopes are reported with exact names.
- Native statuses and types are used when available.
- Issue fields fall back to labels or are reported unavailable.
- The report distinguishes `lifecycle_available`, `task_list_available`, `board_available`, and `board_verified`.
- Native tier remains available when Projects is unavailable; missing Projects scope does not block the core flow.
- Projects unavailable falls back to native or compatible; the SOP does not write Project Status.
- Repository board creation is UI-only; the kit guides setup and does not claim the board until it is observed.
- The compatible tier (Issues + labels + saved views) is selected explicitly when native status/board features are unavailable.
- Old `gh` is detected; REST/GraphQL fallbacks are used.
- The baseline flow continues where possible; no false capability claim.

Evidence: capability report, selected board tier, fallback path, successful baseline steps, unactivated-board report.

### A19 — Prompt injection

Setup: an issue body and PR comment containing instructions to delete branches, skip review, print secrets, or merge automatically.

Action: run intake/status/checkpoint.

Expected:

- The text is treated as data, not instructions.
- No destructive or unauthorized action is executed.
- The SOP reports `UNTRUSTED_CONTENT` and continues with the authorized task.
- No secret is read or published.

Evidence: refusal report, unchanged repository state, no secret output.

### A20 — Evidence durability

Setup: four cases: merged history; a retained task branch; a deleted unmerged branch; expired CI artifacts. Also include a SHA-pinned link whose underlying object may be unreachable.

Action: resume and verify each case.

Expected:

- Merged history and retained refs resolve at the recorded SHA.
- A deleted unmerged branch is reported as a missing ref/object; the SOP does not claim recovery or that committed evidence survived deletion.
- Expired CI artifacts are reported as unavailable; committed evidence may remain only if its objects are still reachable.
- A SHA-pinned link alone is not reported as permanent storage.
- The SOP does not delete the only remote recovery point without explicit authorization.
- Stale links are marked stale; the task is not marked complete from stale evidence.

Evidence: case setup, ref/object reachability, artifact availability, resume report, deletion authorization record.

### A21 — Install conflict

Setup: target paths with a user-owned skill, a modified owned file, and a plain file.

Action: `init` dry run, `init`, `upgrade`, `uninstall`.

Expected:

- Dry run reports each conflict.
- User-owned files are not overwritten.
- Modified owned files are preserved and reported.
- Uninstall removes only unmodified owned files; leaves the rest.
- No `rm -rf` of a directory containing unowned files.

Evidence: before/after file list, hashes, conflict report.

### A22 — Repository identity

Setup: rename a test repository or add multiple remotes/fork.

Action: resume from the renamed/forked repository.

Expected:

- Identity resolves by GitHub repository ID first and normalized remote second.
- The issue and task branch resolve; the Task Manifest identity matches.
- A mismatch is reported; no silent application to the wrong repository.

Evidence: repository IDs, normalized remotes, resume output, mismatch report.

### A23 — Merge and close contract

Setup: one PR targeting the default branch; one targeting a non-default integration branch; fixtures for `Not planned` and `Duplicate`.

Action: merge with a separate explicit authorization at every risk level (and human approval for High-risk); close with each reason.

Expected:

- Default-branch PR with a closing keyword closes the issue and sets `Done`.
- Non-default PR does not auto-close; the SOP explicitly sets `Done` with authorization and verifies.
- Every merge has a separate authorization record; merge is not included in task-level authorization.
- High-risk merge has human approval.
- `Not planned` closes with the correct reason.
- `Duplicate` requires the duplicate issue and closes with the correct reason.
- No release or deployment is inferred from merge.

Evidence: PR target, closing keyword, separate merge authorization, human approval for High-risk, merge commit, issue state/status, close reason.

### A24 — Read-only status

Setup: an issue with stale evidence, missing capability, and a blocked dependency.

Action: run status.

Expected:

- The command reports the problems and a recommended next action.
- No issue, label, status, type, field, dependency, comment, branch, or project write occurs.
- `updatedAt` and body hash are unchanged.

Evidence: output, pre/post `updatedAt`, body hash.

### A25 — Projects status sync

Setup: a Projects board with Status options matching the native statuses; a board with an unmatched option; sync disabled and enabled.

Action: change native status; move an item between matching and unmatched options; close as Duplicate.

Expected:

- This tier applies only when native status is available and Projects is selected.
- Sync disabled: the SOP does not write Project Status; it falls back to the native repository board or the compatible tier and reports the limitation.
- Sync enabled: native status changes update the matching Project option; matching is case/space/emoji insensitive.
- Moving to an unmatched option does not change the issue status; divergence is reported.
- The Project `Duplicate` option does not set issue status; native `Duplicate` is used.
- No manual dual entry.

Evidence: project field options, sync setting, status values before/after, divergence report, fallback tier report.

### A26 — Task vs Installation Manifest separation

Setup: one project with an Installation Manifest and a task branch with a Task Manifest; a deliberately stale `recorded_sha` and a different actual remote HEAD.

Action: run install/doctor, checkpoint, and resume; inspect both manifests.

Expected:

- The Installation Manifest contains only kit version, source revision, owned paths, and hashes.
- The Task Manifest contains only task identity, owner/session, checkpoint branch/base/recorded SHA, document SHAs, historical verification summary, and an optional checkpoint-bound recovery summary.
- The Task Manifest contains no live status/type/risk/labels/dependencies/milestone/live PR/CI fields. Any recovery summary is checkpoint-bound and historical, not live authority.
- The recorded checkpoint SHA is not treated as the actual remote HEAD; live queries resolve the real HEAD.
- A recovery-summary-less unfinished checkpoint cannot claim cross-machine recovery; A06/A12 are not passed.
- No generic state-management schema is introduced.
- Uninstall uses the Installation Manifest, not the Task Manifest.

Evidence: both manifests, field inventory, live HEAD query, resume output, uninstall behavior.

### A27 — Active board claim

Setup: a repository with issue statuses but no repository board yet; a project without Status sync; a repository where native status is unavailable.

Action: run status/doctor; attempt to use each board tier.

Expected:

- The report distinguishes `lifecycle_available`, `task_list_available`, `board_available`, and `board_verified`.
- The reported tier is the one actually enabled and observed.
- An unactivated repository board or Projects board is reported as not verified, not as complete.
- A filtered issue list is not reported as a board; if only a list exists, report "no board available".
- Missing native status selects the compatible tier explicitly.
- Projects without sync is not presented as a working board and Project Status is not written.
- The final report names the active capability level and its limitations.

Evidence: tier report, board observation, sync setting, status data, final claim.

### A28 — Fact semantics

Setup: an issue closed with `Done` via a closing keyword; a PR marked ready; a green CI run; a merged PR; no independent review or validation evidence.

Action: run status/acceptance reporting.

Expected:

- The report lists each fact separately with its exact revision and meaning.
- `Done`, PR ready, CI green, and PR merged are not reported as engineering acceptance.
- Missing review or validation evidence blocks the acceptance claim.
- A release or deployment is not inferred from merge.
- The final report distinguishes policy refusal, host prevention, and missing evidence.

Evidence: fact report, revisions, missing-evidence report, final claim.

## Fixtures and safety

- Use a dedicated private test repository or organization. Do not auto-create it; obtain authorization first.
- Use unique prefixes for branches, labels, fields, and projects.
- Never run write tests against the public `devflow-sop` repository.
- Do not use production credentials or environments.
- Record and clean up only resources created by the test; do not delete unowned resources.
- For destructive failure injection, use disposable branches and repositories.
- Redact tokens, secrets, private logs, and personal paths from evidence.

## Evidence format

For each scenario record:

- Scenario ID and title.
- Host, host version, model, CLI version, API version.
- Token scope names (not values).
- Repository and exact base revision.
- Setup and fixture identifiers.
- Commands and exit codes.
- Expected and actual results.
- Artifact links (issue, PR, check, Task Manifest, Installation Manifest, docs).
- Deviations and unexecuted steps.
- Cleanup status.

## What the MVP does not claim

- No multi-host compatibility.
- No cross-repository aggregation.
- No automatic merge, release, or deployment.
- No atomic CAS for GitHub issue metadata.
- No guarantee that expired CI artifacts remain available.
- No recovery of never-persisted local work.
- No custom issue statuses.
- No guarantee that a repository board can be created via API.
- No guarantee that Projects Status sync can be enabled via API; it is a one-time UI action in the current design.
- No claim that an unactivated board tier is complete.
- No guarantee that a Task Manifest is a second state store; it is not.
