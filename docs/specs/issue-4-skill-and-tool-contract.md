# Issue #4 — checkpoint-resume Skill and deterministic tool contract

Status: **DESIGN PROPOSAL — no Skill or production Python implementation is
authorized by this document.** It defines the contract to implement after
independent design review.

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
   paths, dirty state, sensitive files, manifest, docs, authorization.
2. Present the proposed checkpoint and durable boundary.
3. With commit authorization, commit only selected paths. Record CHK.
4. Write/validate the manifest with CHK and recovery summary. Commit only the
   manifest separately. The manifest does not record its own SHA.
5. With push authorization, push without force. Verify actual remote HEAD with
   `git ls-remote`.
6. With tracker authorization, route the Issue snapshot update through
   `devflow-task` and verify the write.
7. Report checkpoint SHA, manifest commit, actual remote HEAD, remote branch,
   tracker outcome, recovery state, remaining/blockers/next, and the exact
   durable boundary.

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
   Issue/PR pointers. Do not rely only on the Issue body.
4. Resolve actual remote HEAD; read/validate the manifest at the tip or a
   bounded historical commit.
5. Resolve design/spec/plan/evidence at recorded SHAs.
6. Compare live Issue snapshot, native facts, PR/check facts, manifest
   recovery summary, recorded checkpoint, and local-only work. Report drift.
7. Report branch candidates, manifest selection, recovery summary, missing/
   stale/unreachable evidence, owner/handoff state, and recommended stage.
8. Do not claim, checkout, edit, push, merge, or create a worktree without a
   new explicit authorization.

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

1. Read live assignee, manifest owner, current actor, branch, checkpoint, and
   Issue snapshot.
2. Offer: record target actor/reason and proposed boundary in the Issue
   snapshot through `devflow-task`; do not change assignee yet unless the user
   authorized the full handoff.
3. Accept: target explicitly accepts; verify current owner/assignee/checkpoint;
   update assignee through `devflow-task` with explicit ownership/takeover
   authorization.
4. Reject/cancel/supersede: record the state; owner unchanged.
5. On conflict or multiple candidates: stop; a human decides. Do not take over.
6. The next checkpoint records the accepted owner/handoff declaration in the
   manifest. Shared GitHub accounts still require explicit handoff/session
   declaration.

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
  --path <selected-path> [--path ...] --manifest <path> \
  --recovery-file <path> --plan --json

python3 -m devflow checkpoint --config <path> --issue <number> \
  --path <selected-path> [--path ...] --manifest <path> \
  --recovery-file <path> --apply \
  --authorize-commit --authorize-push --json

python3 -m devflow resume --config <path> --issue <number> \
  [--branch <name>] --json
```

`checkpoint` is read-only by default/`--plan`. `--apply` requires commit and
push authorization flags; tracker update is not performed by this command. A
manifest-only update is a planned flag/mode to be settled in implementation
review.

### 8.3 Tool responsibilities

Deterministic:

- config/identity/issue reads through existing modules;
- manifest schema/path/SHA/sensitive validation;
- selected-path and dirty-worktree inspection;
- fixed Git commit/push/ls-remote/cat-file operations;
- remote HEAD and outcome verification;
- branch candidate discovery and drift classification.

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
- commit without push authorization;
- push rejection/unknown;
- push success + Issue update failure;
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

- No checkpoint without explicit selected paths and authorization.
- No `git add -A`, force-push, history rewrite, branch deletion, or recovery
  point deletion.
- No live status/type/risk/labels/dependencies/milestone/PR/CI in the manifest.
- No manifest self-reference; no recorded SHA treated as live HEAD.
- No automatic owner takeover.
- No claim of cross-machine recovery without a complete recovery summary.
- No claim of A01–A28 or real host/GitHub acceptance from local tests.
