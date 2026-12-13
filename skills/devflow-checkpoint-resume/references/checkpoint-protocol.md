# Checkpoint protocol

A checkpoint is a verified task revision plus a separate manifest commit. It is
not merge, review approval, engineering acceptance, or `Done`.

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
   recovery, document SHAs, owner, and handoff state.
6. Commit only the manifest (and locator when custom) separately.
7. Re-read the remote head and compare it with the expected value.
8. Compute the actual push range relative to the remote task ref (not merely the
   base history), authorize its digest, push with an explicit source and
   destination, and re-read the actual remote head.
9. Update the Issue only with separate tracker authorization.

## Forbidden

No `git add -A`/`.`/pathspec magic, no stash/reset/clean, no force or
force-with-lease, no tag/other-branch push, no blind retry, no claim that a
fast-forward push is CAS, and no automatic tracker write.
