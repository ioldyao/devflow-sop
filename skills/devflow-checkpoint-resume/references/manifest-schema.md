# Manifest schema reference

Schema: `devflow.task-manifest/v1`.

Required: `task` identity (`repository_id`, `repository_full_name`,
`issue_number`, `issue_node_id`), `owner` (`actor`, `claimed_at`), and
`checkpoint` (`branch`, `base`, `recorded_sha`, `verified_at`).

Optional: `checkpoint.base_sha`, `documents` (design/spec/plan/evidence/
change_note with `path` + full SHA), `verification`, `review`, `recovery`,
`handoff`, `extensions`.

Rules:

- `recorded_sha` is the checkpoint commit, never the manifest commit.
- `verified_at` is local verification time only.
- A complete recovery has `completed`, `remaining`, `blockers`, and `next`.
- Document paths are repo-relative regular-file paths; symlinks/gitlinks are
  not recoverable document files.
- Handoff records include source/target actor and optional agent/session,
  state, requested time, optional branch/checkpoint.
- No live status/type/risk/labels/dependencies/milestone/PR/CI/board state.
- Unknown schema is rejected; unknown top-level fields are warnings only when
  safe; unknown fields inside recognized objects are rejected.
- Maximum 64 KiB; `extensions` maximum 8 KiB; strict timestamps and full SHAs.

The manifest is checkpoint-bound historical context, not live task authority.
