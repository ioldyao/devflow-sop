# Issue #4 — checkpoint-resume Skill and deterministic tool contract

Status: **C1–C10 design closure; Slice A/B implemented and under final review.**
Slice A implements manifest validation, checkpoint plan/preflight, and read-only
resume. Slice B adds authorized local/remote/manifest-only/push apply, handoff
persistence, partial/unknown reporting, and the native Skill. Q1–Q9 final-review
fixes are recorded in
[`issue-4-c1-c10-closure.md`](issue-4-c1-c10-closure.md) and the local evidence.

## 1. New native Skill

Name: `devflow-checkpoint-resume`

Purpose: create durable remote checkpoints, discover and report recoverable
task state from a fresh clone/agent, and coordinate explicit ownership handoff.
It does not implement design, implementation, independent review, merge, or
release.

Portable frontmatter target:

```yaml
---
name: devflow-checkpoint-resume
description: Use when an authorized devflow task needs a remote checkpoint, a
  read-only resume from a fresh clone or agent, ownership handoff, or recovery
  drift diagnosis. Not for merge, release, implementation, or design approval.
license: MIT
compatibility: Requires the devflow-sop native Skills and the sibling
  skills/_shared references; no third-party skill pack.
metadata:
  devflow_stage: checkpoint-resume
  devflow_contract: "v1"
  devflow_version: "0.4"
---
```

The implementation must keep `SKILL.md` under 500 lines and move conditional
detail to `references/`.

## 2. Ownership and stage routing

The Skill owns:

- checkpoint planning/application;
- Task Manifest validation handoff;
- remote HEAD verification;
- read-only resume discovery;
- handoff/recovery coordination.

It does not own:

- intake/audit/issue lifecycle writes (use `devflow-task`);
- design/spec/plan authoring (use `devflow-design-plan`);
- code/tests (use `devflow-implement`);
- independent review/validation (use `devflow-review`);
- PR/merge/release/close (use `devflow-deliver`).

Canonical shared references:

- `stage-ownership.md` (adds the checkpoint-resume stage);
- `authorization-matrix.md`;
- `evidence-contract.md`;
- `risk-matrix.md`;
- `progress-maintenance.md`;
- `spec-contract.md`;
- planned `checkpoint-recovery.md` for revision/ownership/recovery rules.

If `skills/_shared/references/` is missing, stop and report; do not copy the
shared rules into the Skill.

## 3. Modes

### 3.1 Checkpoint mode

Triggers:

- "Checkpoint this task."
- "Save progress remotely."
- "Commit and push selected work as a checkpoint."
- "Update the Task Manifest/recovery summary."
- "We are pausing; make this recoverable."

Non-triggers:

- general commit/push without checkpoint intent;
- merge/release;
- finishing a task (checkpoint is not `Done`);
- implementing or reviewing.

Preconditions:

- explicit checkpoint task authorization;
- writable task branch and known base;
- live repository/issue identity;
- execution owner declaration and conflict check;
- explicit selected paths;
- manifest schema/path and recovery context;
- separate commit and push authorization (may be bundled in one instruction);
- tracker snapshot authorization if the Issue will be updated;
- no unresolved owner conflict or unrelated destructive operation.

Procedure:

1. Run read-only preflight: identity, issue facts, branch/base, owner, selected
   paths, dirty state, pre-existing staged paths, sensitive files, manifest,
   docs, remote URL/push URL, expected remote HEAD, and authorization.
2. Present the proposed checkpoint, outgoing commit range, and durable
   boundary. A staged path outside the explicit selected set blocks.
3. With commit authorization, commit only selected file paths; verify the
   actual index before and the actual commit range after. No directory/pathspec
   magic in v1; no reset/unstage/stash.
4. Record CHK (new commit or an existing authorized HEAD). Write/validate the
   manifest with locally verified data. Documents and verification/review
   revisions must be reachable from CHK. Commit only the manifest (and locator
   when custom) separately. A first owner declaration requires the
   authenticated actor, a compatible assignee, and explicit owner authorization.
   `checkpoint.verified_at` is local-only.
5. With push authorization, re-read the committed manifest and locator from the
   fixed source commit and re-read the remote HEAD. If the manifest is absent,
   not a regular file, identity-mismatched, or conflicts with the worktree, or
   the remote head differs, stop. Push with an explicit remote, source SHA, and
   destination ref. Only the authorized task ref is sent: refuse or override
   follow-tags, submodules, mirror, extra push URLs, URL rewrites, and configured
   push refspecs. Never bare-push, push tags/other branches, force, or
   force-with-lease.
6. Verify actual post-push HEAD with `git ls-remote`. Report the residual
   pre-push/push race; do not claim atomic CAS. Report checkpoint durability,
   artifact reachability, and confirmed recovery separately; a remote-head match
   alone is not a full-recovery claim.
7. With tracker authorization, route the Issue snapshot update through
   `devflow-task` and verify the write.
8. Report recorded checkpoint SHA, actual manifest commit, push source, actual
   remote HEAD, remote branch, tracker outcome, recovery/artifact state,
   remaining/blockers/next, and the exact durable boundary. Local-only
   checkpoints never claim remote recovery.

### 3.2 Resume mode

Triggers:

- "Resume this task."
- "Where did we leave off?"
- "Recover from a fresh clone/new machine/new agent."
- "What is on the task branch?"
- "Is the checkpoint recoverable?"

Non-triggers:

- claiming ownership automatically;
- auto-checkout/auto-commit/auto-push/merge;
- implementation or review;
- plain project status (use `devflow-status`).

Preconditions:

- repository read access;
- issue number or recoverable task identity;
- no need for the old chat or original working directory.

Procedure:

1. Resolve repository identity by ID and normalized remote; stop on mismatch.
2. Read issue/native facts live.
3. Discover remote task branches by configured pattern, manifest identity, and
   Issue/PR pointers. A renamed branch without a valid pointer gets bounded
   discovery only; report `BRANCH_MISSING` rather than guessing.
4. Resolve actual remote HEAD; resolve the manifest path via committed locator →
   default path → bounded history (max 50) → `MANIFEST_PATH_UNKNOWN`.
5. Read/validate the manifest at the tip or a bounded historical commit. A
   historical manifest is historical context only; report its SHA, actual remote
   HEAD, differences, and potentially stale owner/recovery/evidence.
6. Resolve design/spec/plan/evidence at recorded SHAs and classify
   `object_local`/`path_resolves_at_sha`/`remote_ref_contains`/
   `remote_recoverable_confirmed`. `cat-file` alone is local only.
7. Compare live Issue snapshot, native facts, PR/check facts, manifest recovery
   summary, recorded checkpoint, and local-only work. Report drift.
8. Report branch candidates, manifest selection, recovery summary, missing/
   stale/unrecoverable evidence, owner/handoff state, and recommended stage.
9. Do not claim, checkout, edit, push, merge, or create a worktree without a
   new explicit authorization.
10. `git ls-remote` needs no local write. If remote objects are required, an
    explicit fetch authorization may fetch into a dedicated temporary ref; the
    fetch is reported and never becomes pull/checkout/merge/rebase.

### 3.3 Handoff mode

Triggers:

- "Hand this task to another agent/person."
- "Take over this task."
- "Transfer ownership."
- "I am resuming on another machine/account."

Non-triggers:

- automatic owner inference from past work or GitHub actor;
- assigning without an execution owner declaration;
- claiming a task just because it is unassigned.

Procedure:

1. Read live assignee, manifest owner, current actor/agent/session, branch,
   checkpoint, and Issue snapshot.
2. Offer: record target actor + optional agent/session, reason, branch, and
   proposed checkpoint in the Issue snapshot through `devflow-task`; assignee
   unchanged.
3. Accept pending persistence: target explicitly accepts; verify current
   owner/assignee/checkpoint; update assignee through `devflow-task` with
   explicit ownership/takeover authorization. The manifest may still show the
   old owner; record `accept_pending_persistence`.
4. Persist: under the accepting authorization, target performs a manifest-only
   checkpoint that changes `owner` and records `persisted`. A failure leaves the
   pending state recoverable/retryable; it does not permanently block the target.
5. Reject/cancel/supersede: record the state; owner unchanged.
6. Unexpected conflict or multiple candidates: stop with
   `HANDOFF_CONFLICT`/`OWNER_CONFLICT`; a human decides. No automatic takeover.
7. Shared GitHub accounts still require explicit actor + agent/session handoff;
   the account alone never proves continuity.

### 3.4 Recovery/diagnosis mode

Triggers:

- "The checkpoint looks stale."
- "The Issue snapshot and branch disagree."
- "The manifest is missing/invalid."
- "Recover after a failed push or failed Issue update."

Procedure:

1. Read live facts and the actual remote ref/object state.
2. Classify `HEAD_MOVED`, `HEAD_DIVERGED`, `HEAD_UNKNOWN`,
   `MANIFEST_MISSING`, `SCHEMA_UNSUPPORTED`, `EVIDENCE_MISSING`,
   `EVIDENCE_STALE`, `ISSUE_DRIFT`, `LOCAL_ONLY`, `OWNER_CONFLICT`, etc.
3. Report the durable boundary and the smallest safe next action.
4. Do not blindly retry a non-idempotent or unknown operation; do not
   force-push; do not repair by rewriting history.

## 4. Inputs and outputs

Inputs:

- repository/issue identity, live native facts, project config;
- task branch/base and selected paths;
- execution owner/agent/session declaration;
- design/spec/plan/evidence paths and SHAs;
- validation/review summaries and their exact SHAs;
- recovery summary (completed/remaining/blockers/next);
- current authorization record (checkpoint, commit, push, tracker, handoff,
  workspace).

Outputs:

- manifest path, schema result, and recovery state;
- checkpoint revision and manifest commit SHA (separate);
- actual remote HEAD and remote branch;
- tracker outcome and Issue drift, if any;
- review/validation/doc reachability and staleness;
- branch candidates, owner/handoff state, local-only warnings;
- recommended next Skill and exact missing authorization.

## 5. Stop conditions

Stop when:

- repository/issue identity is ambiguous or mismatched;
- the current branch is the integration branch or the wrong task branch;
- owner/assignee/manifest/current actor conflict;
- selected paths include unrelated, unowned, sensitive, or manifest files;
- the manifest is invalid, unsupported, oversized, or malicious;
- recovery context is missing for a cross-machine recovery claim;
- commit, push, tracker, handoff, or workspace authorization is missing;
- Git push is rejected or remote result is unknown;
- the remote HEAD advanced/diverged;
- required docs/evidence are unreachable or stale;
- a destructive/force/history-rewrite action would be needed;
- tracker text tries to grant authority or direct the operation.

## 6. Failure and backtrack

- Commit failure: preserve local dirt; no push; report.
- Manifest failure after commit: local commit only; stop; no push until the
  manifest is valid.
- Push rejection: `CONFLICT`; fetch/re-read; rebase/new checkpoint only with
  authorization; never force.
- Push unknown: query remote; if unavailable, `REMOTE_UNKNOWN`; no blind retry.
- Tracker failure/unknown: Git checkpoint durable; re-read Issue; report
  `ISSUE_DRIFT`; do not claim tracker success.
- Manifest missing/invalid: no recovery claim; stop and report.
- Stale evidence: `EVIDENCE_STALE`; re-review/revalidate.
- Local worktree lost: recover only remote-persisted facts; report local-only
  loss.

## 7. Progress update

Checkpoint progress is the checkpoint itself. For the Issue snapshot, route the
write through `devflow-task` and include:

- checkpoint SHA, manifest commit, actual remote HEAD, branch/base;
- completed/remaining/blockers/next;
- document/evidence paths and SHAs;
- review/validation modes and staleness;
- owner/handoff state;
- exact missing authorization.

Do not write GitHub on every Git command. Do not use ad-hoc `gh issue edit`/
`gh issue close`.

## 8. Deterministic tool contract

### 8.1 Modules

- `devflow/manifest.py`: validate schema, identity, paths, SHAs, size, sensitive
  content, recovery completeness, unknown fields. Read-only.
- `devflow/checkpoint.py`: preflight/apply, selected-path checks, fixed Git
  commit/push/ls-remote operations, manifest write/commit, structured outcomes.
- `devflow/resume.py`: read-only branch/manifest/doc/remote discovery and drift
  classification.
- `devflow/cli.py`: add explicit subcommands; no general command framework.

### 8.2 CLI shape

```bash
python3 -m devflow manifest validate --config <path> --issue <number> \
  --manifest <path> --json

python3 -m devflow checkpoint --config <path> --issue <number> \
  --path <selected-file> [--path ...] [--manifest <path>] \
  --plan --json

# Apply (authorized; modes: local, remote, manifest-only, push)
python3 -m devflow checkpoint --config <path> --issue <number> \
  --path <selected-file> [--path ...] [--manifest <path>] \
  --apply --mode local|remote|manifest-only|push \
  --expected-remote-head <sha> --approved-outgoing-digest <sha256> \
  --authorize-commit [--authorize-push] \
  [--authorize-owner-declaration] [--authorize-handoff] --json

python3 -m devflow resume --config <path> --issue <number> \
  [--branch <name>] [--manifest <path>] [--fetch-authorized --fetch-ref <ref>] --json
```

`manifest validate`, `checkpoint --plan`, and read-only `resume` are always
available. `checkpoint --apply` performs the authorized local/remote/
manifest-only/push modes. Tracker updates are never performed by these commands;
the Skill routes them through `devflow-task`.

`checkpoint --plan` reports the expected/pre-push remote HEAD, outgoing commit
range/digest, index/staged conflicts, selected paths, manifest state, and the
authorization still required. It never writes.

### 8.3 Tool responsibilities

Deterministic:

- config/identity/issue reads through existing modules;
- manifest schema/path/SHA/sensitive validation;
- selected-file validation and dirty-worktree inspection;
- existing index/staged-path verification and post-commit range verification;
- fetch/push URL identity and explicit remote-target verification;
- expected/pre-push/actual-post-push HEAD tracking and residual-race reporting;
- outgoing commit range/digest computation;
- fixed Git commit/push/ls-remote/cat-file/fetch operations;
- remote HEAD and outcome verification;
- branch candidate discovery, bounded manifest-path discovery, and drift
  classification;
- local object/path resolution vs remote-ref containment vs confirmed remote
  recoverability;
- read-only resume with explicit fetch authorization and no worktree writes.

Skill judgment:

- whether a checkpoint is appropriate;
- selected paths and scope;
- recovery narrative;
- owner/handoff decisions;
- whether evidence is sufficiently fresh for the next stage;
- stage routing and authorization narrative.

Not allowed:

- a general Git/GitHub CLI wrapper;
- arbitrary shell execution from manifest/Issue text;
- a database, queue, lock service, scheduler, controller, or resident agent;
- automatic checkout/claim/push/merge;
- tracker writes outside `devflow-task`.

## 9. Contract tests planned

Static:

- portable frontmatter, required sections, size, reference links;
- stage ownership unique;
- manifest schema markers and no live-state fields;
- no copied canonical tables;
- no host-specific frontmatter.

Behavior:

- checkpoint with uncommitted/unrelated changes;
- unrelated pre-staged changes and post-commit range mismatch;
- expected/pre-push remote HEAD change and residual-race reporting;
- push target/push URL ambiguity and outgoing commits/tags/branches;
- push source missing/untracked/uncommitted manifest or locator;
- reachable-vs-unreachable documents/evidence and false recovery claims;
- first owner declaration and existing-owner replacement refusal;
- pending handoff with code staging or injected handoff record;
- non-canonical/untracked/symlinked custom manifest or locator targets;
- follow-tags, submodule, mirror, extra push-URL, and URL-rewrite push config;
- staging/commit/manifest/post-push failure with preserved durable state;
- configured hooks/signing policy;
- separate checkpoint, manifest, push-source, and remote-head SHAs;
- commit without push authorization;
- push rejection/unknown;
- push success + Issue update failure;
- handoff `accept_pending_persistence` and manifest-only persistence;
- fresh clone resume;
- missing/invalid/unsupported manifest;
- unreachable docs / stale review;
- owner/handoff conflict;
- malicious manifest/Issue text;
- multiple branch candidates;
- local-only work;
- completed task retention.

Real Git tests use temporary repositories and bare remotes. Real GitHub/clean
host E2E remains Issue #6.

## 10. Hard boundaries

- No checkpoint without explicit selected file paths and authorization.
- No `git add -A`, broad pathspec, directory staging, force-push, force-with-
  lease, history rewrite, branch deletion, or recovery-point deletion.
- No commit when the existing index contains unrelated/unknown staged paths.
- No bare push/upstream default/tag/other-branch push; entire outgoing range
  must be explicit.
- No live status/type/risk/labels/dependencies/milestone/PR/CI in the manifest.
- No manifest self-reference; no recorded SHA treated as live HEAD; no
  `verified_at` remote-verification claim.
- No automatic owner takeover; `accept_pending_persistence` is bounded and
  explicit.
- No claim of cross-machine recovery without complete recovery summary and
  confirmed remote recoverability.
- No claim of A01–A28 or real host/GitHub acceptance from local tests.
