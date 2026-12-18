# Checkpoint and recovery (shared)

A checkpoint is a Git-persisted, verified task revision. It may persist
incomplete stage work with honest tests/review/remaining facts and is not task
completion, PR creation, merge readiness, or engineering acceptance. The Task
Manifest is a separate, checkpoint-bound historical record. Live Issue/native
GitHub facts remain authority.

## Rules

- A remote checkpoint push is not a PR and does not require a PR. An ordinary
  task-branch push may nevertheless trigger host CI under project policy; no PR
  does not mean no CI. Before any remote push, identify/report the host CI
  trigger policy/resource impact from project rules/docs and read-only CI
  configuration; never edit host CI. This check is within existing push
  authorization, not a new permission gate; do not re-ask covered authorization.

- Commit and manifest commits are separate; the manifest never records its own
  commit SHA.
- `verified_at` is local verification only. Remote verification is a separate
  report fact.
- A fast-forward push is conditional, not CAS. Re-read the remote before push,
  report the residual race, and re-read after push.
- Local-only work never claims remote recovery. A local object or caller-supplied
  ref does not prove remote recoverability; use a controlled fetch or clone.
- Push mode validates the manifest and locator at the fixed source commit. A
  valid worktree manifest is not proof that the pushed source contains recovery
  state.
- The remote used for reads and the actual push target must resolve to the same
  repository. Pre/post HEAD reads use the fixed push target; repository A's
  HEAD never proves repository B's write.
- Remote checkpoint durability, reachability of referenced documents/evidence,
  complete recovery context, and confirmed remote recovery are separate claims.
  A successful push is not by itself a full-recovery claim.
- Only the authorized task ref is pushed: no tags, submodule updates, mirror
  refs, additional push URLs, or URL-rewrite destinations.
- Commit/push hooks and signing are project policy, not optional checkpoint
  ceremony. If they are configured, stop with a typed error rather than
  bypassing them.
- Resume is read-only by default and never auto-claims, checks out, edits,
  pushes, or merges.
- Ownership is a declaration/conflict check, not a lock. A first owner
  declaration needs the authenticated actor, a compatible assignee, and
  explicit authorization. Handoff persistence is a manifest-only operation
  under explicit authorization; branch/checkpoint and target agent/session
  bindings are required when declared. A local-only persisted handoff does not
  permit normal code work until its commit is confirmed on the remote.
- Do not store live status/type/risk/labels/dependencies/milestone/PR/CI/board in
  the manifest.
- On partial/unknown outcomes, report the durable boundary and stop. Never
  blindly retry or repair the user's worktree.
- Tracker update is separate. A failed Issue update leaves an Issue drift but
  does not erase a Git checkpoint.

Use the `devflow-checkpoint-resume` Skill for routing and the fixed
`devflow manifest|checkpoint|resume` tools for deterministic evidence.
