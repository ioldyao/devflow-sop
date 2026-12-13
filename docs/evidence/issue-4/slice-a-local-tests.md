# Issue #4 — Slice A local verification evidence

Status: **LOCAL VERIFICATION — independent review pending.**
Date: 2026-12-14. Scope: Slice A read-only manifest validation, Git fact
queries, checkpoint planning, and resume discovery only.

This record contains actual commands and results from the task branch
`design/issue-4-durable-checkpoint-handoff-recovery`. It is not independent
review, GitHub platform acceptance, or a claim that A01–A28 passed.

## Commands and results

```text
$ python3 -m compileall -q devflow tests
(exit 0)

$ python3 -m unittest discover -s tests -v
Ran 314 tests in 3.441s
OK

$ git diff --check
(exit 0)
```

The 314 tests include the pre-existing Issue #2/#3 suite and the new Slice A
tests. No pre-existing test was removed or skipped.

## Slice A test coverage

| File | Coverage |
|---|---|
| `tests/test_manifest.py` | Schema version, duplicate keys, required fields, URL-safe node IDs, identity mismatch, traversal paths, sensitive content, incomplete recovery reported without a recovery claim, empty documents, same-actor/different-agent handoff |
| `tests/test_ownership.py` | Owner match/unclaimed, non-owner handoff required, accepted pending-persistence target, agent/session mismatch, multiple assignees |
| `tests/test_manifest_cli.py` | Independent `devflow manifest validate` JSON success/failure and exit codes |
| `tests/test_gitfacts.py` | Real temporary Git repository and bare remote: HEAD/branch/status/index, path-at-SHA, commit paths, symlink escape, remote head, containment, outgoing range, branch-pattern discovery, manifest discovery |
| `tests/test_checkpoint_plan.py` | Plan performs no write; unrelated staged path blocks; outgoing range and digest; wrong approved digest fails closed; detached HEAD refused; manifest path cannot be part of selected checkpoint paths; sensitive file refused |
| `tests/test_checkpoint_base.py` | Remote integration-branch advance conflicts with the expected SHA; stale/non-ancestor base is refused |
| `tests/test_resume.py` | Real bare remote: remote head, manifest at tip, unconfirmed vs confirmed remote evidence, dedicated `refs/devflow/fetch/` evidence, independent clone check, custom locator path, historical manifest context, identity mismatch, missing manifest partial report, malformed locator fail-closed, dirty worktree local-only |
| `tests/test_snapshot.py` | Structured Issue snapshot parsing; opaque prose returns unknown; duplicate/fenced headings do not become false drift |
| `tests/test_cli_checkpoint_resume.py` | No-network CLI integration with a mocked GitHub reader and real temporary Git/bare remote; resume JSON and checkpoint-plan read-only behavior |

Real Git behavior is tested with temporary repositories and local bare
remotes. The independent-clone test creates a separate clone from the bare
remote and resolves the checkpoint commit/path there. No test touches the
developer worktree, a real business repository, or global Git configuration.

## Deliberately not executed

- Production checkpoint commit/push executor (Slice B).
- Handoff mutation or manifest-only owner persistence (Slice B).
- Full `devflow-checkpoint-resume` Skill (Slice B).
- Real GitHub checkpoint/lifecycle/Issue writes for this feature.
- Disposable remote test repository or clean-host E2E (Issue #6).
- Any merge, close, release, force-push, or recovery-point deletion.
- Any A01–A28 acceptance status change.

## Known limits recorded by the implementation

- A checkpoint/resume CLI run still reads live Issue identity from GitHub; the
  local Git behavior itself is covered without network.
- `expected_remote_head` supplied by a caller is distinct from the observed
  plan-time head; the residual pre-push race and absence of CAS are reported.
- A missing Issue manifest is reported as a partial read-only result; malformed
  persisted locator and identity/schema errors fail closed.
- Remote recoverability claims require separately authorized fetch evidence or
  live-remote-tip confirmation; `git cat-file` alone never claims remote
  recovery.
- Historical manifests are reported as historical context, not live authority.
