# Issue #5 — Installation Manifest and Distribution Inventory schemas v1

Status: **Design closeout for I1–I9.** Schemas are approved for implementation; no manifest has been written to a real user project. `devflow.installation/v1` is distinct from `devflow.task-manifest/v1`.

## 1. Purpose and separation

The Installation Manifest records which distribution payload files were placed in a project and the hashes used by `doctor`, `upgrade`, and `uninstall`. It is ownership evidence, not execution authority and not a task record. The Distribution Inventory describes one immutable release payload and is the source of expected paths, roles, sizes, and hashes.

Neither document may contain task/issue identifiers, live status/type/risk/labels/dependencies/milestone/PR/CI/board facts, checkpoint SHAs, recovery summaries, task progress, credentials, environment values, user/machine names, host-specific absolute paths, caches, executable instructions, fetch URLs, arbitrary deletion globs, or hashes presented as signatures. Project policy is not owned; `.devflow/config.json` is excluded from both documents except as a forbidden path.

Default paths:

- `.devflow/installation.json` — project-local ownership record.
- `<distribution-dir>/distribution.json` — release inventory.
- `.devflow/installation.pending.json` — bounded operation journal, not a schema-owned manifest.

## 2. Common encoding and limits

- UTF-8 JSON, object at top level, no comments, no duplicate object keys anywhere.
- Maximum document size 64 KiB; maximum 2,000 file records; maximum aggregate declared `size` 16 MiB.
- Unknown top-level keys and unknown keys inside known objects are rejected; no silent preservation.
- Arrays have documented element types. `files` is sorted ascending by normalized `path` using ordinal string comparison; duplicate exact or case-folded paths are rejected.
- Digest fields are 64 lowercase hex characters; `source_commit` is 40 lowercase hex characters.
- No NaN/Infinity, numeric-string coercion, booleans used as integers, or localized timestamps.
- The Distribution Inventory's canonical bytes are UTF-8 `json.dumps(..., sort_keys=True, ensure_ascii=False, separators=(",", ":"))` plus one trailing LF. Its SHA-256 is the distribution digest.

## 3. Distribution Inventory — `devflow.distribution/v1`

```json
{
  "schema": "devflow.distribution/v1",
  "version": "0.2.0",
  "source_commit": "0123456789abcdef0123456789abcdef01234567",
  "license": "MIT",
  "files": [
    {
      "path": ".claude/skills/devflow-status/SKILL.md",
      "role": "portable_skill",
      "sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
      "size": 4321
    },
    {
      "path": ".devflow/bin/devflow.py",
      "role": "launcher",
      "sha256": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc",
      "size": 1234
    },
    {
      "path": ".devflow/LICENSE",
      "role": "license",
      "sha256": "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd",
      "size": 1080
    }
  ]
}
```

Rules:

- `schema` exactly `devflow.distribution/v1`.
- `version` is 1–64 characters matching `^[0-9A-Za-z][0-9A-Za-z._+-]*$`.
- `source_commit` is a full lowercase 40-hex revision selected by the caller. It is a provenance pin, not proof that the local source matched that commit; the builder hashes the exact bytes it copied and refuses implicit branch/network resolution.
- `license` is the SPDX identifier for the distribution; v1 requires `MIT`.
- `files` records exactly the installable payload, sorted and unique as above. It excludes itself (`distribution.json`), the Installation Manifest/journal, project config, caches, credentials, generated state, task artifacts, and Git metadata.
- Required roles/files: exactly one `launcher`, at least one `tool`, one `license`, one `notice` (`.devflow/THIRD_PARTY_NOTICES.md`), one `metadata` (`.devflow/METADATA.json`), the seven `portable_skill` trees, and the shared references. The inventory never lists `distribution.json`; its digest is external to itself.
- File paths follow §5 path rules and role mapping. Inventory content is rejected if it contains symlinks/special files, forbidden paths, unknown roles, missing required files, duplicate/case-colliding paths, or a file whose observed size/hash differs from its record.

Role mapping:

| Role | Allowed path |
|---|---|
| `launcher` | exactly `.devflow/bin/devflow.py` |
| `tool` | begins `.devflow/kit/devflow/` and ends `.py` |
| `portable_skill` | begins `.claude/skills/devflow-*/` |
| `shared_reference` | begins `.claude/skills/_shared/references/` and ends `.md` |
| `license` | exactly `.devflow/LICENSE` |
| `notice` | exactly `.devflow/THIRD_PARTY_NOTICES.md` |
| `metadata` | exactly `.devflow/METADATA.json` |
| `distribution_metadata` | exactly `.devflow/distribution.json`; manifest-only, not an inventory row |

## 4. Installation Manifest — `devflow.installation/v1`

```json
{
  "schema": "devflow.installation/v1",
  "kit": {
    "version": "0.2.0",
    "source_commit": "0123456789abcdef0123456789abcdef01234567",
    "distribution_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  },
  "installed_at": "2026-12-14T12:00:00Z",
  "files": [
    {
      "path": ".claude/skills/devflow-status/SKILL.md",
      "role": "portable_skill",
      "sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
      "size": 4321
    }
  ]
}
```

### 4.1 `schema`

Exactly `devflow.installation/v1`. Any other/missing/non-string/trailing variant is `INSTALL_SCHEMA_UNSUPPORTED`; no migration or downgrade.

### 4.2 `kit`

Required object with exactly `version`, `source_commit`, `distribution_sha256`.

- `version`: same release-identifier rule as the inventory, and equal to the selected pin.
- `source_commit`: full lowercase 40-hex, equal to the inventory's `source_commit`.
- `distribution_sha256`: lowercase SHA-256 of the exact inventory bytes, equal to the installed `distribution.json`; this is the independent-of-self digest for the metadata record. An operator may supply the same digest independently as `--distribution-sha256`; a mismatch stops verification/install/upgrade.

The tuple (`version`, `source_commit`, `distribution_sha256`) is the installation pin. It is meaningful only when selected from a trusted/reviewed distribution. The manifest cannot make an untrusted pin trustworthy.

### 4.3 `installed_at`

UTC RFC 3339 with seconds and `Z`. Informational only; never freshness or authorization proof.

### 4.4 `files[]`

Each record has exactly `path`, `role`, `sha256`, `size`.

- `path`: normalized project-relative POSIX path, at most 512 characters, relative to the project root. Reject empty/absolute/drive/UNC/leading-slash/backslash/NUL/control/empty/`.`/`..`/dot-or-space-ending/`.git`/reserved metadata paths. Case-fold collisions are rejected.
- `role`: one of the manifest roles below; must equal the inventory entry for that path, except `distribution_metadata`.
- `sha256`: lowercase SHA-256 of installed bytes, equal to the inventory and observed file (except the metadata record, checked against `kit.distribution_sha256`).
- `size`: non-negative integer, equal to inventory and observed length.

The manifest lists manifest-time payload files including the single `.devflow/distribution.json` record. It may not list `.devflow/config.json`, Task Manifests, task docs, settings, user Skills, directories, symlinks, devices, sockets, hard-link aliases, journals, or Git metadata. Directory ownership is not recorded; directory creation/removal is derived only from listed files.

## 5. Path, role, and file safety

All paths are POSIX-relative regardless of host. The governed roots are `.devflow/bin/`, `.devflow/kit/`, `.claude/skills/`, `.devflow/LICENSE`, `.devflow/THIRD_PARTY_NOTICES.md`, `.devflow/METADATA.json`, and `.devflow/distribution.json`. Path policy does not grant ownership of every file beneath a root: each file must also be in the trusted inventory and match its role mapping.

Before any read/write/delete, the implementation checks every existing component with lstat-equivalent semantics, rejects symlinks/reparse points/escaping/no-longer-contained paths, and does not follow destination links. Special files and multiply linked destinations are refused where detectable; otherwise the ambiguity is reported and the operation stops. A normalized path that collides with another path under case-folding is refused before mutation.

## 6. Validation procedure

Validation is fail-closed and performs no writes:

1. Read at most 64 KiB + 1 byte; larger is invalid. Parse strict JSON with duplicate-key rejection at every depth.
2. Require an object and supported schema; otherwise `INSTALL_SCHEMA_UNSUPPORTED`.
3. Check exact keys/types/limits/sorted unique records/path and role rules.
4. For an inventory, verify deterministic bytes, required files, version/source pin, hashes/sizes, and forbidden content.
5. For a manifest, load the manifest, then compare with the trusted inventory supplied by the selected source or explicit prior baseline. Compare every non-metadata record to the inventory; compare `distribution_metadata` to `kit.distribution_sha256` and observed bytes.
6. If an independent expected distribution digest is supplied, compare it before accepting the inventory. Verify each destination with lstat-equivalent checks: regular file, no symlink/reparse, contained, expected size/hash.
7. Report per path: `verified`, `missing`, `modified`, `unsafe_type`, `unowned_or_unknown`, `inventory_missing`, `journal_unknown`, or `unknown`.

A manifest/inventory with any schema/path/record error is not used for mutation. File verification failure does not alter the manifest automatically.

## 7. Trust boundary, independent baseline, and tamper detection

A file is eligible for upgrade replacement or uninstall removal only when all hold:

1. A valid supported v1 manifest.
2. A supported role/path and exact trusted inventory entry identified by the pin.
3. A safe project-relative destination with ordinary file type and containment.
4. Current size/hash equal to the trusted baseline. Upgrade requires the prior trusted inventory; uninstall may use the manifest plus an explicit prior inventory/source.

Writing a path into the manifest does not grant deletion rights. A hand-added user path fails inventory/role comparison and remains `unowned_or_unknown`.

Detectable without external truth: malformed/unknown schema; duplicate/malformed/traversal paths; role/path violations; duplicate/case collisions; inventory mismatch; missing/modified files; symlinks/unsafe types/escaping components; journal/disk inconsistency.

Not detectable without an independent baseline: a coordinated rewrite of manifest, payload, and locally available inventory; replacement of the complete kit with an internally consistent set; who changed bytes or when.

v1 has no signature, trusted timestamp, remote attestation, database, or immutable root. Doctor reports `local_consistency` and `independent_baseline` separately (`verified`/`unverified`/`not_available`) and never claims “tampering detected” without external evidence. Upgrade/uninstall require explicit `--prior-source <distribution-dir>` or `--prior-inventory <path>`; absence stops with `INSTALL_SOURCE_UNVERIFIED`. A project-local prior path may be supplied explicitly but is reported as `baseline_scope: project_local`, not independent authenticity. A fresh distribution built from a selected source commit/digest provides the independent baseline; a locally edited pin does not.

## 8. Journal facts and ownership

The journal is bounded to 64 KiB and uses `devflow.installation-journal/v1`. Explicit `--resume-journal` recovery requires the same operation and target pin, validates the previous-manifest digest and every path/role/action/expected hash, skips only re-verified completed entries, continues only `planned` entries whose pre-state still matches, and preserves evidence/stops on `attempted`, `unknown`, user-modified, or conflicting state. Completion status must match the action (`create`→`created_confirmed`, `replace`→`replaced_confirmed`, `delete`→`deleted_confirmed`). Install, upgrade, and uninstall support journal-only completion after every recorded path and the target manifest/payload fully verify; uninstall re-checks that no manifest payload remains before deleting metadata. A journal entry may not name `.devflow/distribution.json`, installation metadata, or a duplicated path; journal updates require the observed prior bytes, and a changed journal stops the operation. It contains operation UUID/kind, start time, previous manifest SHA-256 (or null), target pin, and per-path `action` (`create`/`replace`/`delete`), `pre_state`, `expected_sha256`, `role`, `planned_at`, `attempt_started_at`, `completed_at`, `observed_after`, and a status of `planned`, `attempted`, `created_confirmed`, `replaced_confirmed`, `deleted_confirmed`, `conflict`, or `unknown`.

- `planned` is not mutation evidence.
- `attempted` is not creation proof even if bytes later match.
- `created_confirmed` requires a completed no-clobber create, successful write/verify, and an after-the-fact journal record.
- `unknown` means attribution cannot be established; preserve and stop.
- The journal never grants ownership by itself; recovery requires matching pin, pre-state, inventory, and observed bytes.

## 9. Outcomes and error codes

| Code | Condition |
|---|---|
| `INSTALL_SCHEMA_UNSUPPORTED` | Missing/unsupported inventory or manifest schema |
| `INSTALL_MANIFEST_INVALID` | Malformed JSON, duplicate key, type/limit/record violation |
| `INSTALL_METADATA_INVALID` | Invalid `METADATA.json`, license/notice mismatch, or inventory digest mismatch |
| `INSTALL_PATH_UNSAFE` | Absolute/traversal/symlink/special/escaping path |
| `INSTALL_INVENTORY_MISMATCH` | Manifest record/pin differs from trusted inventory |
| `INSTALL_FILE_MODIFIED` | Owned path bytes/size differ from trusted baseline |
| `INSTALL_FILE_MISSING` | Expected path absent |
| `INSTALL_CONFLICT` | Unowned/incompatible destination or no-clobber failure |
| `INSTALL_RECOVERY_REQUIRED` | Interrupted journal or inconsistent durable state |
| `INSTALL_SOURCE_UNVERIFIED` | No trustworthy pin/inventory/prior baseline |
| `INSTALL_METADATA_MISSING` | Required license/notice/metadata file absent |

A valid manifest is not a success outcome. Operation-level `confirmed_success` requires post-operation verification of all requested files and metadata.

## 10. Evolution rules

- v1 readers accept only v1; unknown versions are `INSTALL_SCHEMA_UNSUPPORTED`, never stripped and continued.
- Additive fields require a new schema version unless explicitly optional/safely ignorable; v1 defines none.
- A future migration must be explicit, reviewed, dry-run, and separately authorized.
- Task Manifest schema is independent; no field/version rule is shared by implication.

## 11. Deterministic fixture expectations

Tests must include valid, malformed, oversized, duplicate-keyed, wrong-schema, unknown-field, path-escaping, symlinked, hard-link, case-colliding, hash-mismatched, inventory-mismatched, license/notice-missing, and journal-inconsistent documents. Each expected result identifies the safe error/state and proves no mutation. These are schema/local checks; they do not prove Claude Code discovery or A11/A17/A21 acceptance.
