# Issue #4 — durable checkpoint, handoff, and recovery design

Status: **C1–C10 design closure; Slice A implementation authorized.** This
design is based on merged `main` at
`255a02fc72f76b16a74eb4d6a3156ab7b92d676c`, the approved v0.2 architecture and
acceptance contract, the Issue #2 lifecycle/tooling design, and the Issue #3
workflow/Skill contracts.

- Issue: [#4](https://github.com/ioldyao/devflow-sop/issues/4)
- Task Manifest schema: [`issue-4-task-manifest-schema.md`](issue-4-task-manifest-schema.md)
- C1–C10 closure: [`issue-4-c1-c10-closure.md`](issue-4-c1-c10-closure.md)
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

- Slice B production implementation of checkpoint commit/push, handoff mutation,
  and the full Skill. Slice A manifest/plan/resume read-only implementation is
  authorized separately.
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
3. **Git push is a fast-forward conditional write, not a strict CAS.** Re-read
   the expected remote HEAD immediately before push and report the residual
   race. GitHub issue metadata has no documented CAS; optimistic pre/post reads
   are reported, not claimed atomic.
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
- **Local checkpoint (authorized commit):** create/record the local checkpoint
  and manifest commit; no push; never claim remote recovery.
- **Remote checkpoint (authorized commit + push):** local checkpoint plus
  explicit push and actual remote-HEAD verification.
- **Manifest-only checkpoint:** update recovery/handoff metadata without a new
  code checkpoint; `recorded_sha` remains the last verified checkpoint SHA.
  This mode is used to persist an accepted handoff owner without forcing an
  empty code commit.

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
   - all pre-existing staged paths;
   - unrelated dirty paths;
   - selected-path overlap with other writers/unknown changes;
   - sensitive filenames/content.
   Do not stash, clean, reset, or silently include unrelated work. Any staged
   path outside the explicit selected set, or of unknown origin, blocks the
   checkpoint.
7. Validate selected paths: repo-relative explicit file paths (including
   deletions), no directories in v1, no pathspec magic, no glob/broad
   staging, no manifest/locator path in the checkpoint commit, no sensitive
   file.
8. Read and validate an existing manifest at the current HEAD, or prepare a new
   one. Invalid manifest -> stop; do not repair by guessing. `verified_at` is
   local verification only; remote verification is a later report fact.
9. Validate document paths/SHAs, local resolution, and redaction scan. Remote
   recoverability is not claimed from `cat-file` alone.
10. Verify explicit authorization for commit, push, tracker, and any fetch
    separately. A single instruction may bundle them; a narrow authorization
    does not expand.
11. Resolve the target remote and its fetch/push URLs. Reject ambiguous or
    multiple push URLs; normalize repository identity. Do not rely on
    `push.default`, upstream, or a bare `git push`.
12. Read `expected_remote_head`; re-read `pre_push_observed_head` immediately
    before any push. A mismatch stops. Compute the entire outgoing commit range
    and a digest for explicit authorization; flag commits outside the task
    branch/base scope. Never push tags, other branches, or unapproved local
    commits.
13. Choose the mode: read-only plan, local checkpoint, remote checkpoint, or
    manifest-only checkpoint. Local-only never claims remote recovery. Existing
    authorized commits may be used as the checkpoint revision; no forced empty
    commit.

### 6.3 Apply sequence

1. Verify the actual index equals the explicit selected set. Stage only those
   paths with `git add -- <path>...`; never `git add -A`, `git add .`, or a
   broad pathspec. Do not reset/unstage/stash/clean user work.
2. Create the code/document/evidence checkpoint commit if selected paths need
   committing, or record an existing authorized HEAD as CHK. After commit,
   verify the actual commit range contains exactly the selected paths and no
   unrelated staged content.
3. Write/update the manifest with:
   - CHK;
   - document paths and CHK-valid SHAs;
   - latest verification/review summaries;
   - complete recovery summary;
   - owner/session/handoff declaration.
   The manifest does not contain its own commit SHA. `checkpoint.verified_at`
   is the local checkpoint revision/manifest-input verification time only.
4. Validate the manifest and commit only the manifest path (and locator when
   custom) in a **separate** manifest commit (MANIFEST).
5. Re-read the remote HEAD (`pre_push_observed_head`) and compare with
   `expected_remote_head`. If changed, stop with `REMOTE_HEAD_CHANGED`. If
   unchanged, push using an explicit remote, explicit local source SHA, and
   `refs/heads/<branch>` destination. Never force or force-with-lease.
6. A non-fast-forward rejection is `CONFLICT`; stop. Ordinary push provides
   fast-forward protection only; the residual race between the pre-push read
   and the push is reported, not claimed atomic.
7. Resolve the actual post-push HEAD with `git ls-remote` and verify it matches
   the local manifest commit. If the remote is unavailable or mismatched,
   report `REMOTE_UNKNOWN`/`HEAD_MISMATCH`; do not update the tracker yet.
8. Through `devflow-task`, update the Issue snapshot with CHK, MANIFEST, actual
   remote HEAD, document/evidence pointers, remaining/blockers/next, and the
   current authorization state. This is a separate write with its own conflict
   checks.
9. Re-read the Issue and report the durable boundary. A successful push with a
   failed/unknown Issue update is a valid Git checkpoint with an Issue drift,
   not a failed checkpoint.

### 6.4 What the tool does vs what Git does

The deterministic checkpoint tool may run fixed, non-interactive Git commands:

- `git status --porcelain=v1`;
- `git rev-parse`;
- `git diff`/`git diff --cached` for selected-path inspection;
- `git add -- <selected paths>`;
- `git commit` with an explicit message;
- `git push <remote> <local-sha>:refs/heads/<branch>` with explicit remote and
  target; never bare `git push`, `--all`, `--tags`, force, or force-with-lease;
- `git ls-remote` for remote HEAD;
- `git cat-file -e` for local document/object resolution only;
- `git merge-base --is-ancestor`/`git rev-list` for remote-ref containment and
  outgoing-range checks.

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
| Unrelated/unknown staged path | Nothing changed | `confirmed_failure` | `INDEX_CONFLICT`; user resolves index; no reset/stash |
| Selected set is a directory/pathspec magic | Nothing changed | `confirmed_failure` | `PATH_INVALID`; require explicit files |
| Outgoing range unclear/contains unapproved commits | Nothing changed | `confirmed_failure` | `OUTGOING_RANGE_UNAPPROVED`; no push |
| Pre-push observed remote HEAD differs from expected | Nothing changed remotely | `confirmed_failure` | `REMOTE_HEAD_CHANGED`; re-read/reconcile; no force |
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

Resume is a **read-only discovery** mode with respect to the user worktree and
task state. It may use `git ls-remote` without local writes. If remote objects
are needed, an explicitly authorized fetch may write local Git objects and a
dedicated temporary ref; it must be reported and must not perform pull,
checkout, merge, or rebase. It never creates business commits, writes remotely,
claims ownership, or edits code.

### 8.1 Discovery sequence

1. Resolve repository by repository ID, normalized remote, and configured
   policy. A mismatch stops with `IDENTITY_MISMATCH`.
2. Read the issue live: status, type, risk, labels, dependencies, sub-issues,
   milestone, linked PRs, reviews, checks.
3. List remote task-branch candidates by the configured branch pattern and by
   issue/PR pointers. A renamed branch without a valid pointer gets bounded
   discovery only; if still unresolved, report `BRANCH_MISSING`; never guess.
4. Resolve each candidate's remote HEAD with `git ls-remote`.
5. Resolve the manifest path: locator at `<docs.root>/<issue>/manifest.path` →
   default `<docs.root>/<issue>/manifest.json` → bounded history (maximum 50
   manifest-touching commits) → `MANIFEST_PATH_UNKNOWN`.
6. Read/validate the Task Manifest at the branch tip, or at a bounded
   historical manifest commit if the tip manifest is missing/invalid. A
   historical manifest is **historical context only**; report its SHA, the
   actual remote HEAD, differences, and potentially stale owner/recovery/
   evidence. Unknown schema never downgrades; identity mismatch/suspicious
   content cannot be bypassed by an older manifest.
7. Resolve design/spec/plan/evidence at their recorded SHAs:
   - `object_local`: object exists locally;
   - `path_resolves_at_sha`: path resolves at the SHA;
   - `remote_ref_contains`: the SHA is contained in a confirmed retained remote
     ref/history;
   - `remote_recoverable_confirmed`: remote containment verified from a
     fetch/clone of that remote, or an explicitly named retained ref with its
     own evidence.
   `git cat-file -e` proves only the first two. Key documents must be
   `remote_recoverable_confirmed` by default.
8. Compare:
   - actual remote HEAD vs manifest commit vs `recorded_sha`;
   - live PR HEAD vs review/validation SHAs;
   - live Issue snapshot vs manifest recovery summary;
   - local worktree dirty/local-only commits vs remote.
9. Report branch candidates, manifest selection (tip/historical), drift,
   missing/stale/unrecoverable evidence, local-only work, owner/handoff state,
   and recommended stage. Do not execute the stage or auto-continue.

### 8.2 Branch and manifest states

| State | Meaning |
|---|---|
| `BRANCH_MATCH` | One candidate branch is unambiguously tied to the issue |
| `BRANCH_AMBIGUOUS` | Multiple candidates; list them and require a human choice |
| `BRANCH_MISSING` | No remote candidate and no valid pointer |
| `MANIFEST_MATCH` | Valid v1 manifest identity matches the live issue |
| `MANIFEST_MISSING` | No manifest at the expected path/history |
| `MANIFEST_HISTORICAL` | Newest valid manifest is older than the branch tip; report why and treat it as historical context only |
| `MANIFEST_PATH_UNKNOWN` | Locator/default/bounded history cannot determine the path; no full-repo scan |
| `SCHEMA_UNSUPPORTED` | Unknown schema version; stop, no downgrade |
| `IDENTITY_MISMATCH` | Manifest repository/issue does not match the live target |
| `HEAD_MATCH` | Remote HEAD equals the manifest commit |
| `HEAD_MOVED` | Remote HEAD advanced but the manifest commit is reachable |
| `HEAD_DIVERGED` | Remote HEAD is not a descendant of the manifest commit |
| `HEAD_UNKNOWN` | Remote ref unavailable/unreadable |
| `FETCH_REQUIRED` | Remote objects are needed but fetch authorization is absent |
| `REMOTE_OBJECTS_UNREADABLE` | Required remote objects/refs cannot be read |
| `EVIDENCE_MISSING` | A recorded document path/SHA is unreachable |
| `EVIDENCE_UNRECOVERABLE` | The object resolves locally but is not contained in a confirmed retained remote ref |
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
- design/spec/plan/evidence at recorded SHAs, when contained in a confirmed
  retained remote ref/history;
- completed/remaining/blockers/next and the recommended stage;
- owner/handoff and drift warnings.

It cannot recover uncommitted/unpushed work, a deleted unmerged branch, expired
CI artifacts, a local machine path, or evidence that resolves only in the source
workspace but is not contained in a retained remote ref. It creates a worktree
only with current authorization. An independent clone is the proof that resume
does not depend on source-workspace-only objects.

## 9. Ownership and handoff

### 9.1 Identity layers

| Layer | Meaning | Not equivalent to |
|---|---|---|
| GitHub authenticated actor | Credential identity | Agent/session identity or ownership |
| Issue assignee | Native assignment declaration | Execution owner lock |
| Manifest `owner.actor` | Declared execution owner | Authenticated actor |
| Manifest `owner.agent`/`session` | Optional host/session declaration | Strong identity or lock |
| Branch/checkpoint | Conditional write boundary | Merge/acceptance |

### 9.2 Handoff states

| State | Meaning | Durable location |
|---|---|---|
| `offered` | Current owner proposes a target actor/session, branch, checkpoint, and reason | Issue snapshot; optional historical manifest handoff |
| `accept_pending_persistence` | Target accepted; Issue assignee may already be updated, but manifest owner is still the previous owner | Issue snapshot + assignee; manifest handoff record |
| `persisted` | Manifest owner/session and handoff record match the accepted target; Issue assignee agrees | Manifest + Issue snapshot |
| `rejected` | Target declined | Issue snapshot |
| `cancelled` | Offer withdrawn before acceptance | Issue snapshot |
| `superseded` | A later handoff replaces the record | Issue snapshot/manifest history |
| Conflict | Unexpected assignee/owner/session mismatch | Report only; no automatic change |

### 9.3 Handoff protocol

- **Offer:** current owner records the proposed target actor and agent/session,
  branch, checkpoint, and reason in the Issue snapshot through `devflow-task`.
  The assignee is not changed yet.
- **Accept pending persistence:** the target explicitly accepts. The Skill
  verifies the current Issue/manifest owner, records the accepted target and
  expected intermediate state, then updates the assignee through `devflow-task`
  (`--owner`; `--take-ownership` only with explicit replacement authorization).
  The manifest still has the old owner until the next manifest commit. This is
  an **expected** intermediate state, not a conflict.
- **Persist:** under the accepting authorization, the target may perform a
  manifest-only checkpoint that changes `owner` and records the handoff state
  as `persisted`. Preflight permits this only when the Issue snapshot/assignee
  and accepted handoff record match the target. If the manifest-only checkpoint
  fails, the pending state remains recoverable and retryable; it does not
  permanently block the target.
- **Reject/cancel/supersede:** record the state in the Issue snapshot; owner
  unchanged.
- **Conflict:** live assignee, manifest owner, current actor, or recorded
  target disagree unexpectedly -> `HANDOFF_CONFLICT`/`OWNER_CONFLICT`; stop.
  A human decides. No automatic bypass.
- **Shared GitHub account:** the handoff target includes actor + optional
  agent/session. The account alone never proves continuity; the explicit
  session declaration distinguishes agents.
- **Resume after handoff:** if the current actor/session is not the manifest
  owner, the result is `HANDOFF_REQUIRED`/`OWNER_CONFLICT`; resume remains
  read-only until the user explicitly authorizes takeover/continuation.

Ownership is a declaration and conflict protection. It is not a distributed
lock, lease, database, or scheduler. The residual Issue-metadata race is
reported; Git push provides fast-forward conditional protection, not an atomic
CAS.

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
- `checkpoint.verified_at` is the local checkpoint revision/manifest-input
  verification time. It is created before push and must not assert remote
  verification. Remote verification is a separate checkpoint-report and
  authorized Issue/PR fact with its own timestamp and observed remote HEAD.
- `cat-file` resolution is local only. Remote recoverability requires
  confirming that the object is contained in a retained remote ref/history,
  preferably from an independent clone.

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

The C1–C10 closure adds these binding decisions:

1. Ordinary fast-forward push is a conditional write, not an atomic
   expected-remote-HEAD CAS. Re-read before push and report the residual race.
2. The actual index is checked before commit and the actual commit range after
   commit; unrelated/unknown staged content blocks. V1 uses explicit file paths,
   not directories or pathspec magic.
3. Push target, source revision, destination ref, and the entire outgoing
   commit range are explicit and verified. No bare push/upstream defaults/tags.
4. Handoff has an explicit `accept_pending_persistence` state and a
   manifest-only persistence path, preventing an accepted handoff from
   deadlocking the target.
5. Document recovery distinguishes local object, path resolution, remote-ref
   containment, and confirmed remote recoverability; independent clone is the
   proof.
6. Historical manifests are historical context only; unknown schema/no identity
   match/suspicious content cannot be bypassed by fallback.
7. `checkpoint.verified_at` is local-only; remote verification is a separate
   report/Issue/PR fact.
8. Local, remote, plan-only, and manifest-only checkpoint modes are distinct;
   existing authorized commits may be CHK without an empty commit.
9. Custom manifest paths use a committed locator and bounded discovery; no
   whole-repo scan.
10. Resume is read-only w.r.t. worktree/task state; any fetch is explicitly
    authorized, into a dedicated temporary namespace, reported, and never
    pull/checkout/merge/rebase.

The seven implementation decisions accepted in the C1–C10 review are:

1. Independent `devflow manifest validate` subcommand.
2. Manifest-only checkpoint support.
3. Renamed branch without a valid pointer: bounded discovery then report, no
   guessing.
4. Manifest 64 KiB; `extensions` 8 KiB.
5. Historical manifest fallback: maximum 50 relevant manifest-touching commits
   by default (testable default, not a performance claim).
6. Issue stores current handoff facts; Manifest stores checkpoint-bound
   historical handoff, with explicit consistency/partial-failure rules.
7. Push-unknown tests use a real local bare remote with controlled result loss,
   not real network disruption.

## 14. Remaining implementation details

- Exact CLI flag spelling for plan/local/remote/manifest-only modes.
- The precise bounded branch-rename discovery command/limits.
- Temp-Git failure-injection mechanics for push unknown/result loss.
- How the Slice B apply tool composes the outgoing-range digest into its
  authorization flags.
- Whether Slice B adds a separate handoff subcommand or keeps handoff as a
  resume/checkpoint mode.

These are implementation details; they do not change the state authority,
authorization model, or revision semantics.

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
