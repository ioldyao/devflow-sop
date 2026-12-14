# Issue #4 — Slice A/B local verification evidence

Status: **LOCAL VERIFICATION — independent final review pending.**
Date: 2026-12-14. Scope: R1–R10, Q1–Q9, and the final Q6/Q4/Q2/Q7
supplements plus Slice B local/remote/manifest-only apply, controlled fetch,
handoff persistence, failure injection, fresh clone, and the
`devflow-checkpoint-resume` Skill.

This record contains actual commands/results from the task branch
`design/issue-4-durable-checkpoint-handoff-recovery`. It is not independent
review, GitHub platform acceptance, a real GitHub checkpoint write, or A01–A28
acceptance.

## Preserved run history

| Stage | Revision | Result |
|---|---|---|
| Slice B initial / R8 fix | `4fee989` | **358 tests, OK** in 11.822s |
| Q1–Q9 closure | `0b94a2d` | **389 tests, OK** in 25.204s |
| Final supplements | `5dec10c` | **394 tests, OK** in 27.333s |
| Independent-review fix | `029c6e9` | **394 tests, OK** in 29.162s |
| Final exact-handoff verification fix | `ad510f2` | **395 tests, OK** in 30.549s |

## Independent review records

- Original external ChatGPT review binding: `0b94a2d7e5cd70fae684dc01a1740aab379070a9`.
- First fresh-context targeted review bound to `5dec10c`: BLOCK (P1: later
  local checkpoints falsely re-blocked after a confirmed handoff); fixed in
  `029c6e9`.
- Second fresh-context targeted review bound to `029c6e9`: BLOCK (chained
  handoff: remote H1 persisted could confirm local-only H2); fixed in
  `ad510f2`.
- Final fresh-context targeted review bound to
  `ad510f2d986c3c4dce6ecd6fa1a10284b9a17325`: **PASS**. It ran the focused
  SafetyContract tests (28 passed) and found no new safety/identity defect.
- The 395-test run above was executed at/for the `ad510f2` substantive tree.
  This evidence-only file change does not claim tests were run at the final
  documentation commit.

Earlier results are retained as historical evidence and are not restated as the
current run.

## Commands and results

```text
$ python3 -m compileall -q devflow tests
(exit 0)

$ python3 -m unittest discover -s tests -v
Ran 395 tests in 30.549s
OK

$ git diff --check
(exit 0)
```

The suite includes the existing Issue #2/#3 tests, Slice A tests, and Slice B
apply/failure-injection/fresh-clone/Q1–Q9/Skill tests. No pre-existing test was
removed or skipped.

## R1–R10 disposition

| ID | Disposition |
|---|---|
| R1 | Resume verifies fetch remote identity before branch/object queries; local file remotes require explicit test isolation. Repository A's Issue cannot be combined with repository B's Git history. |
| R2 | Caller `--fetched-ref` values are local claims only. Only an internally performed, explicitly authorized controlled fetch (dedicated `refs/devflow/fetch/` ref) or independent clone can set `remote_recoverable_confirmed`. |
| R3 | Plan/apply reject the integration branch, detached HEAD, wrong worktree, and branches outside the configured task pattern without an explicit branch exception. Manifest branch/base must match policy. |
| R4 | Git environment overrides (`GIT_DIR`, `GIT_WORK_TREE`, index/object/config injection) are rejected; literal pathspecs, bounded argv, no shell, filters/diff helpers and hooks/signing inspected. Project hooks/signing are respected or the operation is refused, never silently bypassed. Worktree/index/commit range verified. |
| R5 | Git errors expose only command/return code/error class; no raw stdout/stderr, credential URL, or unverified content. Synthetic credential test added. |
| R6 | Authenticated actor comes from auth evidence; `--actor` is an expected-actor check and mismatch stops. Agent/session remain declarations. |
| R7 | `accept_pending_persistence` requires source owner, exact target assignee, target actor/agent/session, branch/checkpoint, current (not historical) manifest, and explicit handoff authorization. Same actor/different agent is supported; missing/mismatched session conflicts. |
| R8 | Resume reports facts/blockers and a limited recommended stage; unconditional implementation is not recommended when owner, manifest, recovery, evidence, drift, or local-only blockers exist. A non-empty persisted `recovery.blockers` list adds `RECOVERY_BLOCKED` and makes `eligible_for_implementation` false. PR/check/dependency facts are explicitly `not_collected` when not read. |
| R9 | History, already-pushed, and actual push ranges are separate; push digest covers the remote-task-ref-relative range; merge commits include both parent path sets; explicit base must be on the integration history. |
| R10 | Dirty, different-branch, ahead, behind, diverged, equal, and unknown local states are distinct; a fresh clone on `main` is not reported as unpushed task work. |

## Q1–Q9 final-review disposition

| ID | Disposition |
|---|---|
| Q1 | Push mode reads and validates the manifest and custom locator from the fixed source commit: regular file, schema/identity, committed discovery, and no conflicting worktree manifest/locator. An untracked manifest, uncommitted change, or unreachable locator blocks the push. |
| Q2 | Push success and remote-head equality are reported as a durable checkpoint, not automatically as full recovery. Recorded checkpoint, documents, and verification/review revisions must be reachable from the source commit; otherwise `RECOVERY_ARTIFACTS_UNREACHABLE` and `remote_recovery=false`. Resume uses the same per-artifact evidence. |
| Q3 | First owner declaration requires the authenticated actor, a compatible Issue assignee, and `--authorize-owner-declaration`. Existing owners change only through a validated authorized handoff/takeover; ordinary requests and `owner_file` cannot replace them. `OWNER_UNCLAIMED` cannot bypass an assignee conflict. |
| Q4 | Pending handoff allows only manifest-only persistence (plus separately authorized remote save), rejects code staging/new checkpoints, requires the committed validated handoff record, and reports local vs remote persistence and completeness. Injected handoff records are refused. |
| Q5 | Custom manifests use only the canonical committed locator and versioned `manifest.json`/`manifest.path` names; manifest and locator must differ, both are committed together, and untracked/unrelated/uncommitted targets, symlinked parents, or a conflicting default/custom locator stop the write. |
| Q6 | Push verifies one actual push URL and explicit source/destination ref; configured push refspecs, mirror remotes, extra push URLs, URL rewrites, and push signing are refused; `push.followTags` and `push.recurseSubmodules` are overridden so no tag, submodule, or other ref is sent. |
| Q7 | Staging, commit-scope, manifest-write/commit, push-timeout, and post-push-read failures preserve observed commit/manifest SHAs, attempted steps, not-attempted tracker work, and unknown remote state. No reset/stash/clean/retry. |
| Q8 | Push reports recorded checkpoint SHA, actual manifest commit SHA, fixed push source SHA, and actual remote HEAD separately; the manifest commit is resolved from Git history and never substituted for the recorded checkpoint. |
| Q9 | Commit and push no longer force-disable hooks/signing. Configured commit hooks, commit signing, pre-push hooks, or push signing stop with `GIT_SIDE_EFFECT`; no test or command bypasses project policy. |

## Supplementary final-gate disposition

| Area | Result |
|---|---|
| Q6 target identity | Plan/apply verify fetch and push targets belong to the same repository. Same GitHub repository with different auth protocols is allowed; local targets are compared by resolved path. A/B different repositories, including different HEADs, are refused before push. Pre/post HEAD reads use the actual push URL. |
| Q4 remote handoff gate | A persisted handoff is checked against the manifest on the remote task ref, not the whole current local HEAD. If that remote manifest is not persisted, the plan/apply reports `handoff_remote_state=local_only/unknown`; normal local/remote/manifest-only checkpoints stop with `HANDOFF_PENDING`, and only an explicitly authorized push may save it. After remote confirmation the state is `confirmed`, and later local checkpoints remain allowed. Missing branch/checkpoint/target agent/session bindings are conflicts, not skipped. |
| Q2 recovery context | `remote_recovery` now requires remote durability, artifact reachability, and a complete recovery context. A valid manifest with absent/incomplete recovery remains historical evidence but cannot claim full task recovery. |
| Q7 target-confirmed exception | If the push command raises/times out but the actual push target already contains the source SHA, the report preserves the command result as unknown while recording the target-confirmed remote durability. No reliable read leaves the result unknown; no retry. |

## Local scenario covered

1. Worktree A applies a local checkpoint (selected code commit + separate
   manifest commit), then pushes to a local bare remote.
2. The task branch is cloned into a separate worktree B with no source
   workspace objects or old session.
3. Resume performs an explicitly authorized controlled fetch into a dedicated
   temporary ref.
4. The checkpoint SHA, manifest commit, design document, recovery
   completed/remaining/blockers/next, and remote containment are recovered.
5. A simulated tracker update failure leaves the Git checkpoint and recovery
   context intact.
6. A fresh isolated agent with no prior conversation context received only the
   JSON resume report (no tools; 0 tool uses) and answered: recommended stage
   `devflow-task`, implementation neither authorized nor eligible because
   `RECOVERY_BLOCKED`, next persisted action to wait for reviewer approval,
   and checks/dependencies/pull requests explicitly `not_collected`.
7. Q1/Q2: an untracked or uncommitted manifest blocks push; a Spec committed
   only on a local side branch is reported `EVIDENCE_UNRECOVERABLE` and a push
   referencing it stays `remote_checkpoint_durable` with
   `recovery_artifacts_reachable=false`.
8. Q3/Q4: first-owner authorization/actor/assignee conflicts stop; ordinary
   checkpoints cannot replace an owner; pending handoff allows only
   manifest-only persistence and distinguishes `local_only` from
   `remote_confirmed`.
9. Q5/Q6: canonical custom locator/manifest commit together; untracked,
   conflicting, symlinked, or non-canonical locator targets stop; push sends
   only the authorized ref with follow-tags/submodule/mirror/rewrite risks
   controlled, and honors the actual push URL.
10. Q7/Q8: injected staging, commit-scope, manifest-scope, push-timeout, and
    post-push-read failures preserve actual local commits and unknown remote
    state; checkpoint, manifest, push-source, and remote HEAD are separate.
11. Q9: executable commit/pre-push hooks and commit signing stop with
    `GIT_SIDE_EFFECT`; no bypass flag is used.
12. Final Q6: fetch and push targets that are different local repositories are
    refused even when both are readable; same repository in path/`file://` form
    is accepted and the actual push URL is read before and after push.
13. Final Q4: after local-only handoff persistence, a normal code checkpoint
    stops with `HANDOFF_PENDING`; after the handoff commit is pushed, the plan
    reports `handoff_remote_state=confirmed`; missing branch/checkpoint/target
    binding is `HANDOFF_CONFLICT`; two later local checkpoints proceed without
    requiring a push after each one. A second local-only handoff following an
    earlier remotely confirmed handoff is still blocked until its own exact
    handoff record is found on the remote ref.
14. Final Q2/Q7: a pushed manifest without a complete recovery context reports
    `remote_checkpoint_durable=true` but `recovery_context_complete=false` and
    `remote_recovery=false`; a push exception with the actual push target
    already at the source SHA preserves command-unknown/target-confirmed facts.

## Deliberately not executed

- Real GitHub checkpoint/lifecycle writes or functional Issue mutations for
  this feature; the Issue snapshot/PR body updates are tracker metadata only.
- Creation of a real remote test repository or cross-account handoff mutation.
- Clean-host E2E, installation, or A01–A28 acceptance (Issue #6).
- Issue #5/#6 work.
- Merge, close, release, force-push, history rewrite, or recovery-point deletion.

## Axx coverage

Local, partial coverage only: A05/A06/A07/A12/A17/A20/A22/A26 are informed by
the implemented checkpoint/recovery evidence. No A01–A28 status is changed;
full execution remains with Issue #6.
