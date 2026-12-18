# Checkpoint protocol

A checkpoint is a verified task revision plus a separate manifest commit. It is
not task completion, stage delivery, PR creation, merge, review approval,
engineering acceptance, or `Done`. It may persist incomplete or not-yet-reviewed
stage work when tests, review state, blockers, and remaining work are recorded
honestly; never call an incomplete checkpoint merge-ready.

## Modes

- **Plan:** read-only preflight.
- **Local:** authorized code/document/evidence commit, then a separate manifest
  commit; no push.
- **Remote:** the same local commits followed by an explicitly authorized push.
- **Push:** push an already committed local checkpoint after the expected remote
  head and outgoing digest are approved.
- **Manifest-only:** update owner/recovery/handoff without a new code commit;
  `recorded_sha` stays the last verified checkpoint.

## Required sequence

1. Read the live Issue, authenticated actor, policy, branch/base, and manifest.
2. Reject the integration branch, detached HEAD, wrong worktree, task-branch
   mismatch, unrelated staged paths, unsafe Git environment, configured
   filters/diff helpers, symlinks, and sensitive content.
3. Inspect the actual index. Stage only explicit literal file paths.
4. Commit only the selected paths; verify the actual commit path set.
5. Build and validate the manifest with `recorded_sha` = checkpoint, complete
   recovery, document SHAs, owner, and handoff state. Documents and any
   verification/review revision must be reachable from the checkpoint.
6. Commit only the manifest (and locator when custom) separately. Push mode
   reads and validates the manifest and locator from the fixed source commit,
   not from the worktree; an untracked or modified worktree manifest blocks.
7. Before any remote push — including an ordinary task branch with no PR or a
   branch with an open PR — identify and report the host project's CI trigger
   policy and resource impact from project rules/docs and read-only CI
   configuration. Do not equate no PR with no CI and never edit host CI
   configuration. This information check is within the existing push
   authorization; do not re-ask a covered permission, ask a focused factual
   question only if needed, and stop if a known policy requires uncovered
   authorization or blocks the push.
8. Re-read the remote head and compare it with the expected value. The fetch
   target used for reads and the actual push target must resolve to the same
   repository; pre/post reads use that fixed push target, so repository A's
   HEAD is never used as evidence for repository B.
9. Compute the actual push range relative to the remote task ref (not merely the
   base history), authorize its digest, push with an explicit source and
   destination, and re-read the actual remote head. Only the approved task ref
   is sent: no tags, submodule updates, mirror refs, extra push URLs, or URL
   rewrite destinations.
10. A remote head match proves the checkpoint ref is durable; it does not by
    itself prove every referenced document/evidence revision is recoverable.
    Report those levels separately. Full remote recovery also requires a
    complete recovery context.
11. Update the Issue only with separate tracker authorization.

## Owner and handoff

A first owner declaration requires the authenticated actor, a compatible
current assignee, and explicit owner-declaration authorization. An existing
owner changes only through a validated, authorized handoff/takeover; an
ordinary checkpoint cannot replace it. Pending handoff persistence is
manifest-only: no code staging or new checkpoint. The handoff must carry
branch/checkpoint and target agent/session bindings when declared; missing
bindings are conflicts, not skipped. A locally persisted handoff whose commit
is not contained in the remote task ref does not permit normal code work; only
an authorized push may confirm it. Report local and remote handoff persistence
separately.

## Hooks and signing

Checkpoint authorization is not a quality or signing bypass. Configured commit
hooks, commit signing, pre-push hooks, or push signing stop the operation with a
typed error. Do not disable project gates to make a checkpoint pass.

## Forbidden

No `git add -A`/`.`/pathspec magic, no stash/reset/clean, no force or
force-with-lease, no tag/other-branch push, no blind retry, no claim that a
fast-forward push is CAS, and no automatic tracker write.
