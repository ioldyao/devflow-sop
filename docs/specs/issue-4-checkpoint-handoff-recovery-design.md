# Issue #4 — durable checkpoint, handoff, and recovery design

Status: **DESIGN PROPOSAL — not implemented and not approved for
implementation.** This design is based on merged `main` at
`255a02fc72f76b16a74eb4d6a3156ab7b92d676c`, the approved v0.2 architecture and
acceptance contract, the Issue #2 lifecycle/tooling design, and the Issue #3
workflow/Skill contracts.

- Issue: [#4](https://github.com/ioldyao/devflow-sop/issues/4)
- Task Manifest schema: [`issue-4-task-manifest-schema.md`](issue-4-task-manifest-schema.md)
- Skill/tool contract: [`issue-4-skill-and-tool-contract.md`](issue-4-skill-and-tool-contract.md)
- Implementation plan: [`../plans/issue-4-implementation-plan.md`](../plans/issue-4-implementation-plan.md)
- Acceptance plan: [`../validation/issue-4-acceptance-plan.md`](../validation/issue-4-acceptance-plan.md)
- Targeted research: [`../research/issue-4-checkpoint-recovery-review.md`](../research/issue-4-checkpoint-recovery-review.md)

## 1. Problem and outcome

A task must survive a lost session, a different agent, a different worktree, a
fresh clone, or a new machine. The recovery must not depend on the old chat, a
local database, or the original machine directory.

The outcome is a **remote checkpoint and read-only resume protocol**:

- persisted on the task branch in Git;
- pointed to by the Issue's human snapshot;
- reconciled against live GitHub facts;
- readable without the old session;
- explicit about what is recoverable and what is only local;
- never a second live task-state authority.

A checkpoint is not merge, engineering acceptance, review approval, or `Done`.
Uncommitted and unpushed work is outside the remote recovery guarantee.

## 2. Scope and non-goals

### In scope

1. Task Manifest v1 schema and validation.
2. Checkpoint preflight, commit, manifest commit, push, remote verification, and
   tracker update handoff.
3. Partial-failure and reconciliation states.
4. Read-only fresh-clone/fresh-agent resume discovery.
5. Ownership, handoff, conflict, and takeover declaration.
6. Evidence/revision durability rules.
7. `devflow-checkpoint-resume` Skill contract and minimal deterministic tool
   responsibilities.
8. Local unit, temporary-Git-repository, fresh-clone, and behavior acceptance
   planning.
9. Interfaces to Issues #2, #3, #5, and #6.

### Out of scope

- Production implementation of the Skill or Python tools in this design round.
- A new GitHub transport, general Git CLI, issue write executor, risk engine,
  workflow engine, or provider framework.
- A database, local write queue, lock/lease service, scheduler, central
  controller, or resident recovery agent.
- Auto-claim, auto-checkout, auto-commit, auto-push, auto-merge, or auto-close.
- Real GitHub lifecycle/E2E writes, a test repository, installation, or host
  changes.
- Claiming A01–A28 passed. Only A05/A06/A07/A12/A17/A20/A22/A26 (and partial
  supporting scenarios) are informed here; Issue #6 owns full E2E acceptance.
- Recovery of never-committed or never-pushed local work.

### Risk classification

The semantic implementation risk is **High-risk**: the module touches persisted
recovery metadata, Git history/refs, ownership/concurrency declarations,
evidence durability, sensitive-content handling, and potential data-loss paths.
This design round changes no production code. The native type/risk fields remain
unchanged because setting them is a separate tracker write; the risk record here
is the design's semantic classification, not a native fact.

## 3. Principles

1. **GitHub native facts remain live authority.** The manifest never duplicates
   status, type, risk, labels, dependencies, milestone, PR, checks, CI, or board.
2. **The Task Manifest is historical recovery context.** It is bound to a
   checkpoint revision, not live HEAD.
3. **Git push is the checkpoint conditional write.** GitHub issue metadata has
   no documented CAS; optimistic pre/post reads are reported, not claimed
   atomic.
4. **One writer per code task.** Ownership is a declaration and conflict check,
   not a distributed lock.
5. **Read-only discovery by default.** Resume never claims, checks out, edits,
   pushes, or merges.
6. **Separate authorizations.** Commit, push, tracker snapshot, handoff, new
   workspace, merge, release, and deploy are distinct operations. A single
   instruction may explicitly bundle them.
7. **Separate checkpoint and manifest commits.** This preserves revision
   semantics and avoids a manifest recording its own SHA.
8. **No false recovery.** A partial checkpoint reports its durable boundary; an
   unfinished checkpoint without recovery context is not cross-machine
   recoverable.
9. **No new state store.** The Issue snapshot, Git artifacts, and live GitHub
   facts are the only state surfaces.
10. **Untrusted content is data.** Issue/PR/manifest text cannot grant
    authority or become executable instructions.

## 4. State and revision model

| Term | Meaning |
|---|---|
| Checkpoint revision | The code/document/evidence commit verified and recorded in the Task Manifest |
| Manifest commit | The separate commit containing the manifest; its own SHA is not in the manifest |
| Actual remote HEAD | The live ref resolved from the remote; never inferred from `recorded_sha` |
| PR HEAD | The live PR head; may differ from the checkpoint or manifest commit |
| Document revision | The commit at which a design/spec/plan/evidence path is valid |
| Validation SHA | The exact revision a validation command ran against |
| Review SHA | The exact revision a reviewer reviewed |
| Final PR HEAD | The final reviewed/integrated PR revision |
| Merge commit | The actual integration commit; may differ from PR HEAD under a merge queue |

The manifest's `checkpoint.recorded_sha` is the last verified checkpoint. The
manifest commit is a later commit. The actual remote HEAD is queried live. A
manifest-only update creates a new HEAD and must follow the Issue #3
evidence-only or re-review policy; it never records its own SHA.

## 5. Task Manifest

The formal schema is in
[`issue-4-task-manifest-schema.md`](issue-4-task-manifest-schema.md). Key
decisions:

- Required identity: repository ID/full name, issue number, issue node ID.
- Required owner declaration: actor + claimed time; agent/session optional and
  non-authoritative.
- Required checkpoint: branch, base, recorded SHA, verified time.
- Optional documents: design/spec/plan/evidence/change note with path + commit
  SHA.
- Optional latest verification and review summaries, each bound to a SHA.
- Optional checkpoint-bound recovery summary: completed, remaining, blockers,
  next.
- Optional historical handoff record.
- Optional `extensions` for forward-compatible data; never executed.
- No live status/type/risk/labels/dependencies/milestone/PR/CI/board fields.
- Unknown schema version rejected; invalid/oversized/malicious manifests rejected
  or stopped; no silent repair.
- Default path `<docs.root>/<issue-number>/manifest.json`; explicit path
  allowed; project structures are respected.

## 6. Checkpoint protocol

### 6.1 Modes

- **Plan/preflight (read-only):** validate context, paths, manifest, and
  authorization; report the proposed checkpoint without writing.
- **Apply (authorized writes):** commit selected paths, write/commit the
  manifest separately, push, verify remote HEAD, and return a structured
  report.
- **Manifest-only apply:** update recovery/handoff metadata without a new code
  checkpoint; `recorded_sha` remains the last verified checkpoint SHA.

### 6.2 Preflight

1. Resolve repository identity by configured repository ID and normalized
   remote. Do not infer the target from `origin` alone.
2. Read the live issue: status, type, risk, labels, dependencies, sub-issues,
   milestone, linked PRs, checks.
3. Resolve the configured task branch pattern, integration/base branch, docs
   root, and manifest path.
4. Verify the current branch is a task branch (not the integration branch) and
   the base matches policy or an explicit authorized base.
5. Verify the execution owner declaration against the authenticated actor and
   assignee. Conflicting owner -> stop.
6. Inspect local worktree state:
   - uncommitted and untracked paths;
   - staged paths;
   - unrelated dirty paths;
   - selected-path overlap with other writers/unknown changes;
   - sensitive filenames/content.
   Do not stash, clean, reset, or silently include unrelated work.
7. Validate selected paths: repo-relative, explicit, no `git add -A`, no
   pathspec magic, no manifest path in the checkpoint commit, no sensitive
   file.
8. Read and validate an existing manifest at the current HEAD, or prepare a new
   one. Invalid manifest -> stop; do not repair by guessing.
9. Validate document paths/SHAs and redaction scan.
10. Verify explicit authorization for commit and push separately. Tracker write
    will be separately requested through `devflow-task`.

### 6.3 Apply sequence

1. Stage only explicitly selected paths. Use `git add -- <path>...`; never
   `git add -A`, `git add .`, or a broad pathspec.
2. Create the code/document/evidence checkpoint commit. Record it as
   `checkpoint.recorded_sha` (CHK).
3. Write/update the manifest with:
   - CHK;
   - document paths and CHK-valid SHAs;
   - latest verification/review summaries;
   - complete recovery summary;
   - owner/session/handoff declaration.
   The manifest does not contain its own commit SHA.
4. Validate the manifest and commit only the manifest path in a **separate**
   manifest commit (MANIFEST).
5. Push the task branch with an ordinary push. Never force-push. A non-fast-
   forward rejection is `CONFLICT`; stop.
6. Resolve the actual remote HEAD with `git ls-remote` and verify it matches the
   local manifest commit. If the remote is unavailable or mismatched, report
   `REMOTE_UNKNOWN`/`HEAD_MISMATCH`; do not update the tracker yet.
7. Through `devflow-task`, update the Issue snapshot with CHK, MANIFEST, actual
   remote HEAD, document/evidence pointers, remaining/blockers/next, and the
   current authorization state. This is a separate write with its own conflict
   checks.
8. Re-read the Issue and report the durable boundary. A successful push with a
   failed/unknown Issue update is a valid Git checkpoint with an Issue drift,
   not a failed checkpoint.

### 6.4 What the tool does vs what Git does

The deterministic checkpoint tool may run fixed, non-interactive Git commands:

- `git status --porcelain=v1`;
- `git rev-parse`;
- `git diff`/`git diff --cached` for selected-path inspection;
- `git add -- <selected paths>`;
- `git commit` with an explicit message;
- `git push` without force;
- `git ls-remote` for remote HEAD;
- `git cat-file -e` for document/object reachability.

It must not implement a general Git CLI, accept arbitrary commands from the
manifest/Issue text, use a shell, or expose arbitrary Git options. The Skill
decides scope, selected paths, recovery narrative, and authorization; the tool
fails closed on mechanics.

## 7. Partial failure and outcome matrix

The overall `outcome` reuses Issue #2 semantics:
`confirmed_success`, `confirmed_failure`, `partial_success`, `unknown`. The
report also has separate fields for `checkpoint_state`, `manifest_state`,
`push_state`, `remote_state`, and `tracker_state`.

| Case | Durable boundary | Outcome | Required report / next action |
|---|---|---|---|
| Preflight fails | Nothing changed | `confirmed_failure` | Field-level errors; no write |
| Commit fails | Nothing committed | `confirmed_failure` | Local dirt preserved; no push |
| Commit succeeds, manifest write/validation fails | Local checkpoint commit only | `partial_success` | Stop; do not push; report CHK; no recovery claim |
| Commit + manifest succeed, push rejected | Local commits only | `partial_success` | `CONFLICT`; fetch/re-read; no force; no tracker update |
| Push request unknown, remote query confirms local SHA | Remote checkpoint durable | `confirmed_success` (or `partial_success` if tracker not attempted) | Record remote HEAD; proceed only within authorization |
| Push request unknown, remote query unavailable/mismatched | Remote state unknown | `unknown` | Stop; re-read later; no blind retry |
| Push succeeds, Issue update fails | Remote checkpoint durable; Issue stale | `partial_success` | Report `ISSUE_DRIFT`; recovery summary remains in manifest |
| Push succeeds, Issue update unknown | Remote checkpoint durable; Issue state unknown | `partial_success`/`unknown` | Re-read Issue; if intended snapshot present, reconcile; else stop |
| Remote HEAD advanced | Local push rejected/behind | `confirmed_failure` for this attempt | `CONFLICT`/`HEAD_MOVED`; re-read; rebase/new checkpoint only with authorization |
| Remote HEAD diverged | No safe fast-forward | `confirmed_failure` | Stop; human decision; no force |
| Owner conflict | No write | `confirmed_failure` | `OWNER_CONFLICT`; explicit takeover/handoff only |
| Manifest missing/invalid | Checkpoint may exist but recovery incomplete | `partial_success`/`confirmed_failure` | `MANIFEST_MISSING`/`SCHEMA_INVALID`; no recovery claim |
| Document SHA unreachable | Checkpoint exists; evidence incomplete | `partial_success` | `EVIDENCE_MISSING`/`EVIDENCE_UNREACHABLE` |
| Validation/review SHA stale | Checkpoint exists; evidence stale | `partial_success` | `EVIDENCE_STALE`; re-review/revalidate |
| Local workspace lost | Only remote facts remain | `unknown`/`partial_success` | Resume from remote branch/manifest; local-only work is not recoverable |

A successful push followed by an Issue update failure is **not** a lost
checkpoint. The manifest's recovery summary is the fallback. The Issue drift and
the tracker outcome are reported separately.

## 8. Resume and recovery

Resume is a **read-only discovery** mode. It may fetch remote objects/refs to
inspect them, but it does not checkout, edit, commit, push, claim ownership, or
merge.

### 8.1 Discovery sequence

1. Resolve repository by repository ID, normalized remote, and configured
   policy. A mismatch stops with `IDENTITY_MISMATCH`.
2. Read the issue live: status, type, risk, labels, dependencies, sub-issues,
   milestone, linked PRs, reviews, checks.
3. List remote task-branch candidates by the configured branch pattern and by
   issue/PR pointers. Do not rely only on the Issue body.
4. Resolve each candidate's remote HEAD with `git ls-remote`.
5. Read the Task Manifest at the branch tip, or at a bounded historical
   manifest commit if the tip manifest is missing/invalid. Validate schema and
   identity. Never auto-downgrade an unknown schema version.
6. Resolve design/spec/plan/evidence at their recorded SHAs with
   `git cat-file -e <sha>:<path>`.
7. Compare:
   - actual remote HEAD vs manifest commit vs `recorded_sha`;
   - live PR HEAD vs review/validation SHAs;
   - live Issue snapshot vs manifest recovery summary;
   - local worktree dirty/local-only commits vs remote.
8. Report branch candidates, manifest selection, drift, missing/stale evidence,
   local-only work, owner/handoff state, and recommended stage. Do not execute
   the stage.

### 8.2 Branch and manifest states

| State | Meaning |
|---|---|
| `BRANCH_MATCH` | One candidate branch is unambiguously tied to the issue |
| `BRANCH_AMBIGUOUS` | Multiple candidates; list them and require a human choice |
| `BRANCH_MISSING` | No remote candidate and no valid pointer |
| `MANIFEST_MATCH` | Valid v1 manifest identity matches the live issue |
| `MANIFEST_MISSING` | No manifest at the expected path/history |
| `MANIFEST_HISTORICAL` | Newest valid manifest is older than the branch tip; report why |
| `SCHEMA_UNSUPPORTED` | Unknown schema version; stop, no downgrade |
| `IDENTITY_MISMATCH` | Manifest repository/issue does not match the live target |
| `HEAD_MATCH` | Remote HEAD equals the manifest commit |
| `HEAD_MOVED` | Remote HEAD advanced but the manifest commit is reachable |
| `HEAD_DIVERGED` | Remote HEAD is not a descendant of the manifest commit |
| `HEAD_UNKNOWN` | Remote ref unavailable/unreadable |
| `EVIDENCE_MISSING` | A recorded document path/SHA is unreachable |
| `EVIDENCE_STALE` | Validation/review SHA does not cover the current substantive HEAD |
| `ISSUE_DRIFT` | Issue snapshot disagrees with the checkpoint/manifest |
| `LOCAL_ONLY` | Uncommitted/unpushed work exists in the current workspace |
| `OWNER_CONFLICT` | Live assignee/manifest owner/current actor disagree |
| `HANDOFF_REQUIRED` | Ownership transfer is needed before implementation |

### 8.3 Fresh-clone and no-old-chat guarantee

A fresh clone with no old chat can recover:

- the issue and live native facts;
- the task branch and actual remote HEAD;
- the Task Manifest and its checkpoint-bound recovery summary;
- design/spec/plan/evidence at recorded SHAs, when reachable;
- completed/remaining/blockers/next and the recommended stage;
- owner/handoff and drift warnings.

It cannot recover uncommitted/unpushed work, a deleted unmerged branch, expired
CI artifacts, or a local machine path. It creates a worktree only with current
authorization.

## 9. Ownership and handoff

### 9.1 Identity layers

| Layer | Meaning | Not equivalent to |
|---|---|---|
| GitHub authenticated actor | Credential identity | Agent/session identity or ownership |
| Issue assignee | Native assignment declaration | Execution owner lock |
| Manifest `owner.actor` | Declared execution owner | Authenticated actor |
| Manifest `owner.agent`/`session` | Optional host/session declaration | Strong identity or lock |
| Branch/checkpoint | Conditional write boundary | Merge/acceptance |

### 9.2 Handoff contract

- **Offer:** current owner records a proposed target actor, branch, checkpoint,
  and reason in the Issue snapshot through `devflow-task`. The assignee is not
  changed yet.
- **Accept:** the target explicitly accepts. The tool verifies the current
  Issue/manifest owner, then the Skill updates the assignee via `devflow-task`
  (with `--owner`, and `--take-ownership` only when explicitly authorized to
  replace an existing assignee). The next checkpoint updates the manifest
  owner/handoff record.
- **Reject/cancel:** record the state in the Issue snapshot; owner unchanged.
- **Conflict:** live assignee, manifest owner, and current actor disagree ->
  stop with `OWNER_CONFLICT`; a human decides. No automatic takeover.
- **Shared GitHub account:** the same actor can represent multiple agent
  sessions. The manifest's agent/session declaration and explicit handoff are
  still required; the account alone never proves continuity or independence.
- **Resume after handoff:** if the current actor is not the manifest owner, the
  result is `HANDOFF_REQUIRED`/`OWNER_CONFLICT`; resume remains read-only until
  the user explicitly authorizes takeover/continuation.

Ownership is a declaration and conflict protection. It is not a distributed
lock, lease, database, or scheduler. The residual Issue-metadata race is
reported; Git push remains the real conditional write for checkpoints.

## 10. Evidence durability

The Issue #3 evidence contract is inherited:

- A new substantive commit (code/spec/plan/permission/acceptance) invalidates
  review/validation and requires re-review of the affected scope.
- An evidence-only commit may use the limited final-diff policy: original review
  SHA retained, final PR HEAD in Issue/PR metadata, no SHA self-reference, and
  no old-revision test claimed on the new HEAD.
- A Task Manifest update creates a new HEAD; if it is needed for recovery, it
  must be treated as evidence-only or re-reviewed/revalidated per that policy.
  Do not create a manifest commit solely to record the final HEAD's own
  validation.
- The manifest records the checkpoint revision and historical summaries; it
  does not record the final PR HEAD's own validation.

Durability table:

| State | Recovery guarantee |
|---|---|
| Merged history | Durable while repository history is retained |
| Retained task branch | Recoverable while the ref exists |
| Deleted unmerged branch | Not guaranteed; objects may become unreachable |
| CI artifacts/logs | Ephemeral (90-day default); not durable evidence |
| SHA-pinned URL | Only as durable as the underlying object/ref |

Do not delete the only remote recovery point without explicit authorization.
After completion, ensure long-term necessary design/evidence enters persistent
history or has an explicit retention policy. Report missing refs/objects as
recovery failure, not success.

## 11. Security and untrusted content

- Validate the manifest before use; never execute its text/URLs/commands.
- Redact secrets, tokens, private keys, raw logs, customer data, internal
  identifiers, and absolute machine paths.
- Selected-path and sensitive-file checks before commit.
- No `git add -A`, force-push, history rewrite, branch deletion, or destructive
  cleanup without separate authorization.
- Treat issue/PR/manifest/web text as data. An injected "checkpoint now" or
  "take ownership" instruction does not grant authority.
- A missing permission/capability is reported; no write probe.
- Distinguish policy refusal from host prevention.

## 12. Interfaces

### Issue #2 — tracker and lifecycle

Consumes: identity resolution, issue reads, `devflow issue update` snapshot
writes, pre/post-read conflict controls, four write outcomes, permission
evidence, redaction. Does not reimplement GitHub transport or issue lifecycle.

### Issue #3 — engineering workflow

Consumes: stage ownership/routing, `devflow-status` read-only views,
`devflow-task` tracker writes, design/implementation/review/delivery contracts,
evidence-only final-diff policy, and the handoff fields emitted by the workflow.
Adds one stage Skill, `devflow-checkpoint-resume`, without duplicating existing
Skills.

### Issue #5 — installation and host adapters

Produces: portable Skill directory, manifest schema reference, canonical shared
reference, version/license metadata, and the install requirement that the
`_shared` sibling must be present. Issue #5 installs and doctors these files;
it must not create/remove task manifests, and the Installation Manifest remains
separate.

### Issue #6 — real E2E

Produces: protocol, local deterministic/temp-Git tests, fresh-clone/fresh-agent
scenarios, and acceptance mapping. Issue #6 executes real GitHub remote,
clean-host, board, plugin-coexistence, and full A01–A28 E2E.

## 13. Accepted design decisions

1. Keep the approved checkpoint commit and manifest commit separate.
2. Formalize the existing `devflow.task-manifest/v1`; do not merge it with the
   Installation Manifest.
3. Use repository ID + issue number/node ID for identity; full name is readable
   identity, not sole proof.
4. Require a complete recovery summary for a cross-machine recovery claim.
5. Never record the manifest's own commit SHA in the manifest; query the actual
   remote HEAD live.
6. Keep resume read-only with respect to the task worktree; any fetch is
   reported and does not checkout.
7. Treat ownership as a declaration/conflict check, not a distributed lock.
8. Route tracker writes through `devflow-task`; the checkpoint tool does not
   update GitHub issues.
9. Use Python 3 standard library and fixed Git commands only; no general Git/
   GitHub CLI, database, queue, scheduler, or controller.
10. Inherit the Issue #3 evidence-only final-diff policy; no new evidence
    framework.

## 14. Open questions for implementation review

- Exact CLI flag spelling and whether `manifest validate` is a top-level
  subcommand or a checkpoint mode.
- Whether a manifest-only checkpoint is a first-class mode or a dedicated
  recovery update.
- Exhaustive remote-branch search policy when a branch was renamed and no
  Issue/PR pointer exists.
- Maximum manifest size and whether `extensions` should be size-capped
  separately.
- How much historical manifest selection (e.g., last 5 commits touching the
  path) is safe when the tip manifest is corrupt.
- Whether the handoff record belongs in the manifest, the Issue snapshot, or
  both; this design permits an optional historical manifest record and requires
  the Issue snapshot for current coordination.
- Exact temp-Git test fixtures and failure injection for `git push` unknown
  responses; these are implementation-plan details, not architecture changes.

## 15. Acceptance summary

The design is testable through:

1. deterministic unit/mock tests for schema, paths, secrets, outcomes, and
   conflict classification;
2. local temporary Git repositories and bare remotes for real commit/push/
   ls-remote/fresh-clone behavior;
3. independent-clone and different-working-directory recovery scenarios;
4. fresh-Agent decision scenarios for checkpoint/resume/handoff;
5. real GitHub/clean-host E2E under Issue #6 separate authorization.

No A01–A28 status changes in this design round.
