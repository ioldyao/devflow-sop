# Issue #4 — Slice A/B local verification evidence

Status: **LOCAL VERIFICATION — independent final review pending.**
Date: 2026-12-14. Scope: R1–R10 closure plus Slice B local/remote/manifest-only
apply, controlled fetch, handoff persistence, failure injection, fresh clone,
and the `devflow-checkpoint-resume` Skill.

This record contains actual commands/results from the task branch
`design/issue-4-durable-checkpoint-handoff-recovery`. It is not independent
review, GitHub platform acceptance, a real GitHub checkpoint write, or A01–A28
acceptance.

## Commands and results

```text
$ python3 -m compileall -q devflow tests
(exit 0)

$ python3 -m unittest discover -s tests -v
Ran 358 tests in 11.822s
OK

$ git diff --check
(exit 0)
```

The suite includes the existing Issue #2/#3 tests, Slice A tests, and Slice B
apply/failure-injection/fresh-clone/Skill tests. No pre-existing test was
removed or skipped.

## R1–R10 disposition

| ID | Disposition |
|---|---|
| R1 | Resume verifies fetch remote identity before branch/object queries; local file remotes require explicit test isolation. Repository A's Issue cannot be combined with repository B's Git history. |
| R2 | Caller `--fetched-ref` values are local claims only. Only an internally performed, explicitly authorized controlled fetch (dedicated `refs/devflow/fetch/` ref) or independent clone can set `remote_recoverable_confirmed`. |
| R3 | Plan/apply reject the integration branch, detached HEAD, wrong worktree, and branches outside the configured task pattern without an explicit branch exception. Manifest branch/base must match policy. |
| R4 | Git environment overrides (`GIT_DIR`, `GIT_WORK_TREE`, index/object/config injection) are rejected; literal pathspecs, bounded argv, no shell, hooks/signing disabled, filters/diff helpers inspected, worktree/index/commit range verified. |
| R5 | Git errors expose only command/return code/error class; no raw stdout/stderr, credential URL, or unverified content. Synthetic credential test added. |
| R6 | Authenticated actor comes from auth evidence; `--actor` is an expected-actor check and mismatch stops. Agent/session remain declarations. |
| R7 | `accept_pending_persistence` requires source owner, exact target assignee, target actor/agent/session, branch/checkpoint, current (not historical) manifest, and explicit handoff authorization. Same actor/different agent is supported; missing/mismatched session conflicts. |
| R8 | Resume reports facts/blockers and a limited recommended stage; unconditional implementation is not recommended when owner, manifest, recovery, evidence, drift, or local-only blockers exist. A non-empty persisted `recovery.blockers` list adds `RECOVERY_BLOCKED` and makes `eligible_for_implementation` false. PR/check/dependency facts are explicitly `not_collected` when not read. |
| R9 | History, already-pushed, and actual push ranges are separate; push digest covers the remote-task-ref-relative range; merge commits include both parent path sets; explicit base must be on the integration history. |
| R10 | Dirty, different-branch, ahead, behind, diverged, equal, and unknown local states are distinct; a fresh clone on `main` is not reported as unpushed task work. |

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

## Deliberately not executed

- Real GitHub checkpoint/lifecycle/Issue writes for this feature.
- Creation of a real remote test repository or cross-account handoff mutation.
- Clean-host E2E, installation, or A01–A28 acceptance (Issue #6).
- Issue #5/#6 work.
- Merge, close, release, force-push, history rewrite, or recovery-point deletion.

## Axx coverage

Local, partial coverage only: A05/A06/A07/A12/A17/A20/A22/A26 are informed by
the implemented checkpoint/recovery evidence. No A01–A28 status is changed;
full execution remains with Issue #6.
