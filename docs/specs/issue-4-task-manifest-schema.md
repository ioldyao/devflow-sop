# Issue #4 — Task Manifest schema contract

Status: **DESIGN PROPOSAL — not implemented, not approved for implementation.**
This document formalizes the existing approved `devflow.task-manifest/v1` draft
from the v0.2 architecture. It does not change GitHub-native state authority,
the Issue #2 write contract, or the Issue #3 workflow contracts.

- Schema: `devflow.task-manifest/v1`
- Default path: `<docs.root>/<issue-number>/manifest.json`; `docs.root` comes
  from project config (default `docs/devflow/tasks`)
- Explicit path override: `--manifest <repo-relative-path>`
- The Task Manifest is a **checkpoint-bound historical recovery record**, not a
  live task-state authority
- The Installation Manifest is separate (`devflow.installation/v1`); the two are
  never merged

## 1. Canonical shape

```json
{
  "schema": "devflow.task-manifest/v1",
  "task": {
    "repository_id": "R_kgDO...",
    "repository_full_name": "owner/repo",
    "issue_number": 4,
    "issue_node_id": "I_kwDO..."
  },
  "owner": {
    "actor": "github-login",
    "agent": "claude-code",
    "session": "opaque-session-id",
    "claimed_at": "2026-12-13T17:30:00Z"
  },
  "checkpoint": {
    "branch": "design/issue-4-durable-checkpoint-handoff-recovery",
    "base": "main",
    "base_sha": "255a02fc72f76b16a74eb4d6a3156ab7b92d676c",
    "recorded_sha": "0123456789abcdef0123456789abcdef01234567",
    "verified_at": "2026-12-13T17:30:00Z"
  },
  "documents": {
    "design": {
      "path": "docs/specs/issue-4-checkpoint-handoff-recovery-design.md",
      "sha": "0123456789abcdef0123456789abcdef01234567"
    },
    "plan": {
      "path": "docs/plans/issue-4-implementation-plan.md",
      "sha": "0123456789abcdef0123456789abcdef01234567"
    },
    "evidence": {
      "path": "docs/evidence/issue-4/checkpoint.md",
      "sha": "0123456789abcdef0123456789abcdef01234567"
    }
  },
  "verification": {
    "sha": "0123456789abcdef0123456789abcdef01234567",
    "status": "passed",
    "command": "python3 -m unittest discover -s tests -v",
    "exit_code": 0,
    "recorded_at": "2026-12-13T17:30:00Z",
    "path": "docs/evidence/issue-4/tests.md"
  },
  "review": {
    "sha": "0123456789abcdef0123456789abcdef01234567",
    "verdict": "ready",
    "independence": "independent",
    "role": "reviewer",
    "recorded_at": "2026-12-13T17:30:00Z",
    "path": "docs/evidence/issue-4/review.md"
  },
  "recovery": {
    "completed": ["checkpoint preflight", "manifest validation"],
    "remaining": ["resume discovery", "handoff"],
    "blockers": [],
    "next": "implement read-only resume discovery"
  },
  "handoff": {
    "from_actor": "previous-login",
    "to_actor": "next-login",
    "state": "accepted",
    "requested_at": "2026-12-13T17:00:00Z",
    "resolved_at": "2026-12-13T17:05:00Z",
    "note": "explicit handoff accepted"
  },
  "extensions": {}
}
```

The example is illustrative. No live status, type, risk, labels, dependencies,
milestone, PR, check, CI, or board field appears.

The tool must be able to read the live repository node ID, issue number, and
issue node ID before writing a v1 manifest. If any required live identity is
unavailable, checkpoint stops with `CAPABILITY_MISSING`/`IDENTITY_UNVERIFIED`;
it does not omit a required identity field or write a weaker manifest.

## 2. Required and optional fields

### Required

| Field | Type | Rule |
|---|---|---|
| `schema` | string | Exactly `devflow.task-manifest/v1` |
| `task.repository_id` | string | GitHub repository node ID; must match the live repository |
| `task.repository_full_name` | string | `owner/repo`; readable identity, not the sole identity proof |
| `task.issue_number` | positive integer | Must match the live issue |
| `task.issue_node_id` | string | GitHub issue node ID; must match the live issue |
| `owner.actor` | string | GitHub login declaring execution ownership |
| `owner.claimed_at` | timestamp | When the owner declaration was made |
| `checkpoint.branch` | string | Task branch name, not the integration branch |
| `checkpoint.base` | string | Integration/base branch name |
| `checkpoint.recorded_sha` | Git object ID | Last verified code/document/evidence checkpoint commit |
| `checkpoint.verified_at` | timestamp | When the checkpoint was verified |

### Optional

| Field | Type | Rule |
|---|---|---|
| `owner.agent` | string | Host/agent name; optional and non-authoritative |
| `owner.session` | string | Opaque session declaration; no machine path or secret |
| `checkpoint.base_sha` | Git object ID | Base revision at checkpoint, when known |
| `documents` | object | Allowed keys: `design`, `spec`, `plan`, `evidence`, `change_note`; each `{path, sha}` |
| `verification` | object | Latest checkpoint-bound validation summary; detailed logs stay in Git/PR/CI |
| `review` | object | Latest checkpoint-bound review summary; detailed report stays in Git/PR |
| `recovery` | object | Checkpoint-bound historical recovery summary |
| `handoff` | object | Latest historical handoff declaration; not a lock or live owner authority |
| `extensions` | object | Forward-compatible data; preserved, never executed or interpreted |

If `documents` is present, at least one document entry is required. If
`recovery` is present, all four fields are required: `completed` (array),
`remaining` (array), `blockers` (array), `next` (non-empty string).

`recovery` is optional in the schema, but an unfinished checkpoint that claims
cross-machine recovery capability **must** include a complete `recovery`
summary. Validation reports `recovery_state: complete|absent|incomplete`. A06
and A12 cannot be claimed when it is not `complete`.

## 3. Field semantics and limits

- `recorded_sha` is the checkpoint commit, not the manifest commit and not the
  live remote HEAD. The manifest never records its own commit SHA.
- `documents.*.sha` is the commit at which that document path is valid. The
  path must resolve at that SHA.
- `verification.sha` and `review.sha` are the exact revisions tested/reviewed.
  They may be older than the live remote HEAD; resume reports staleness.
- `recovery` is historical fallback context. It is not current native status
  and must not be used to overwrite the Issue snapshot or native facts.
- `handoff` records the latest declared handoff for recovery/audit. The current
  execution owner is still a declaration, not a distributed lock.
- `extensions` is preserved but never used to grant authority, select commands,
  or override schema fields.
- Maximum manifest size: **64 KiB**. Maximum string: 4,000 characters unless a
  tighter field limit is stated. Maximum `completed`/`remaining`/`blockers`
  items: 20 each. Maximum document entries: 8. Maximum `extensions` serialized
  size: 8 KiB.
- Timestamps use UTC `YYYY-MM-DDTHH:MM:SSZ`; fractional seconds and offsets are
  rejected for deterministic comparison.
- Git object IDs use full lowercase 40- or 64-hex characters; abbreviated SHAs,
  refs, and URLs are rejected.
- Paths are repo-relative POSIX paths: no absolute path, drive letter, leading
  slash, `..`, `~`, backslash, NUL/control character, or `.git` segment.
- No secrets, tokens, private keys, raw logs, customer data, absolute machine
  paths, or personal environment paths.

## 4. Validation contract

A validator returns a structured result:

```json
{
  "ok": true,
  "schema": "devflow.task-manifest/v1",
  "manifest_path": "docs/devflow/tasks/4/manifest.json",
  "warnings": [],
  "errors": [],
  "unknown_fields": [],
  "recovery_state": "complete",
  "identity": {"repository_match": true, "issue_match": true}
}
```

Validation is read-only. It does not repair, rewrite, or execute the manifest.

### Error outcomes

| Code | Meaning | Required behavior |
|---|---|---|
| `SCHEMA_UNSUPPORTED` | Unknown schema version | Reject; do not silently downgrade or select an older manifest |
| `SCHEMA_INVALID` | Invalid JSON, duplicate key, missing required field, wrong type, unknown key inside a recognized object | Reject; report the field path |
| `MANIFEST_TOO_LARGE` | Manifest exceeds 64 KiB | Reject without deep parsing or outputting the body |
| `SENSITIVE_CONTENT` | Token/private-key/secret pattern or forbidden path/content | Reject; do not print the sensitive value |
| `PATH_INVALID` | Absolute/traversal/non-POSIX/forbidden path | Reject |
| `SHA_INVALID` | Abbreviated, non-hex, or malformed Git object ID | Reject |
| `LIVE_STATE_DUPLICATION` | Recognized live tracker field appears where the schema forbids it | Reject; the Issue/native API remains authority |
| `IDENTITY_MISMATCH` | Repository/issue identity does not match the live target | Stop; never apply to another repository or issue |
| `RECOVERY_CONTEXT_INSUFFICIENT` | Unfinished checkpoint claims recovery but `recovery` is absent/incomplete | Valid manifest may be reported, but no cross-machine recovery claim |

Unknown **top-level** fields are preserved and reported as warnings when safe.
Unknown fields inside `task`, `owner`, `checkpoint`, `documents`,
`verification`, `review`, `recovery`, or `handoff` are rejected to avoid
ambiguous semantics. Forward-compatible data belongs in `extensions`.

## 5. Malformed, malicious, and partial manifests

- Missing manifest: `MANIFEST_MISSING`; resume may still show live Issue/branch
  facts but must not claim recovery context.
- Invalid manifest: `SCHEMA_INVALID`; do not guess fields.
- Unknown future schema: `SCHEMA_UNSUPPORTED`; do not auto-downgrade.
- Oversized manifest: `MANIFEST_TOO_LARGE`; do not load the full body into
  context.
- Manifest with executable-looking text or URLs: treated as data; never
  executed. URL fields are not fetched automatically.
- Manifest with a wrong repository/issue identity: `IDENTITY_MISMATCH`; stop.
- Manifest with unreachable document SHAs: `EVIDENCE_MISSING` from resume, not a
  validator parse error. The manifest may be structurally valid but not
  recovery-complete.
- Manifest with stale review/validation SHAs: `EVIDENCE_STALE` from resume.
- Manifest with no recovery summary on an unfinished task: structurally valid,
  `recovery_state: absent`; no A06/A12 claim.

## 6. Separation from live state

The Task Manifest must not contain live:

- lifecycle status or state reason;
- issue type;
- risk field/label;
- labels;
- dependencies/blocked-by;
- sub-issue tree;
- milestone;
- PR state or PR HEAD;
- CI/check state or board state.

Those are read live from GitHub/Git. The Issue body remains the human-readable
current snapshot. The manifest may contain the checkpoint-bound
`recovery.completed/remaining/blockers/next` summary, but it is historical and
must not be treated as current authority.

Reserved live-state keys (`status`, `state`, `lifecycle`, `type`, `risk`,
`labels`, `dependencies`, `blocked_by`, `sub_issues`, `milestone`,
`pull_request`, `pr`, `checks`, `ci`, `board`) are rejected at the top level and
inside recognized objects with `LIVE_STATE_DUPLICATION`, even when they would
otherwise look like unknown fields. `verification.status` is a validation
outcome, not a lifecycle status. `extensions` may not carry live tracker state;
the validator rejects reserved live-state keys there as well.

The Installation Manifest remains separate and contains only kit version,
source revision, owned paths, and hashes. It never contains task state.

## 7. Example: unfinished checkpoint with recovery context

```json
{
  "schema": "devflow.task-manifest/v1",
  "task": {
    "repository_id": "R_kgDOWREKBA",
    "repository_full_name": "ioldyao/devflow-sop",
    "issue_number": 4,
    "issue_node_id": "I_kwDO..."
  },
  "owner": {
    "actor": "ioldyao",
    "agent": "claude-code",
    "session": "opaque-session-4",
    "claimed_at": "2026-12-13T17:30:00Z"
  },
  "checkpoint": {
    "branch": "design/issue-4-durable-checkpoint-handoff-recovery",
    "base": "main",
    "recorded_sha": "0123456789abcdef0123456789abcdef01234567",
    "verified_at": "2026-12-13T17:30:00Z"
  },
  "documents": {
    "design": {
      "path": "docs/specs/issue-4-checkpoint-handoff-recovery-design.md",
      "sha": "0123456789abcdef0123456789abcdef01234567"
    }
  },
  "recovery": {
    "completed": ["manifest schema design"],
    "remaining": ["resume implementation", "handoff tests"],
    "blockers": [],
    "next": "implement resume discovery"
  }
}
```

This example is unfinished and recovery-capable because `recovery` is complete.
The manifest's own commit SHA is deliberately absent.

## 8. Manifest path and project structure

- Default path: `<docs.root>/<issue-number>/manifest.json`.
- `docs.root` is project policy, defaulting to `docs/devflow/tasks`.
- An explicit `--manifest` path may be used when the project has a different
  structure, including `docs/superpowers` or an OpenSpec tree.
- The path must remain inside the repository and must not traverse outside it.
- Do not force migration to `docs/devflow` or `.claude/epics`.
- The manifest is committed on the task branch, not on the integration branch.

## 9. Schema versioning

- `devflow.task-manifest/v1` is the only accepted version in this design.
- Unknown versions are rejected with `SCHEMA_UNSUPPORTED`.
- Unknown top-level optional fields are preserved with warnings; they are not
  interpreted.
- A future schema version requires its own design, migration/validation rules,
  and tests. Do not auto-migrate in v1.
- Installation Manifest versioning is separate and belongs to Issue #5.
