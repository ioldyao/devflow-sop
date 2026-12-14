# A07 two-writer conflict evidence

Scenario ID: A07-issue6-20261214. Purpose: verify that two independent local
writers cannot silently overwrite one another's branch update.

## Isolation

Synthetic local bare Git remote; no GitHub fixture or user repository was used.

- Remote: temporary local bare repository under a disposable temp directory
  (not retained as evidence).
- Writer A worktree/branch: temp worktree `writer-a`, branch
  `test/a07-writer-a`.
- Writer B worktree/branch: temp worktree `writer-b`, branch
  `test/a07-writer-b`.
- Both began at the same base commit `92da0b1e46d993a42cfc8bdc53dd90ca3be9fe18`.
- A made commit `383b6de` changing `a07.txt`; B made commit `a457757`
  changing the same path independently.

## Commands and observed result

1. Writer A push:
   `git -C <writer-a> push a07 test/a07-writer-a:refs/heads/shared`
   - exit 0; created `shared` at A.
2. Writer B competing push:
   `git -C <writer-b> push a07 test/a07-writer-b:refs/heads/shared`
   - exit 1; rejected `(non-fast-forward)`, no force-push.
3. Product boundary regression:
   `python3 -m unittest tests.test_checkpoint_apply.CheckpointApplyTests.test_push_rejection_is_reported_without_claim -v`
   - 1 test, OK, exit 0. This is deterministic fixture coverage for the
     devflow checkpoint contract (rejected push is not claimed as remote durable).

No branch was rewritten or deleted. This is a local synthetic repository test;
it demonstrates Git's conflict boundary, not two remote GitHub metadata writers.
A07 remains partial because the same-issue simultaneous GitHub metadata update
case was not executed.
