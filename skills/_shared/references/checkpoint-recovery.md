# Checkpoint and recovery (shared)

A checkpoint is a Git-persisted, verified task revision. The Task Manifest is a
separate, checkpoint-bound historical record. Live Issue/native GitHub facts
remain authority.

## Rules

- Commit and manifest commits are separate; the manifest never records its own
  commit SHA.
- `verified_at` is local verification only. Remote verification is a separate
  report fact.
- A fast-forward push is conditional, not CAS. Re-read the remote before push,
  report the residual race, and re-read after push.
- Local-only work never claims remote recovery. A local object or caller-supplied
  ref does not prove remote recoverability; use a controlled fetch or clone.
- Resume is read-only by default and never auto-claims, checks out, edits,
  pushes, or merges.
- Ownership is a declaration/conflict check, not a lock. Handoff persistence is
  a manifest-only operation under explicit authorization.
- Do not store live status/type/risk/labels/dependencies/milestone/PR/CI/board in
  the manifest.
- On partial/unknown outcomes, report the durable boundary and stop. Never
  blindly retry or repair the user's worktree.
- Tracker update is separate. A failed Issue update leaves an Issue drift but
  does not erase a Git checkpoint.

Use the `devflow-checkpoint-resume` Skill for routing and the fixed
`devflow manifest|checkpoint|resume` tools for deterministic evidence.
