# Issue #5 — Installation Manifest schema v1

Status: **Proposed schema for design review.** Not implemented; no manifest has been written to a real project. `devflow.installation/v1` is distinct from `devflow.task-manifest/v1`.

## 1. Purpose and separation

The Installation Manifest records which release payload files the installer placed in a project and the hashes used by `doctor`, `upgrade`, and `uninstall`. It is ownership evidence, not execution authority and not a task record.

It must never contain:

- task/issue identifiers, live status/type/risk/labels/dependencies/milestone/PR/CI/board facts;
- checkpoint SHAs, recovery summaries, checkpoint ownership/handoff state, or task progress;
- project policy beyond the path/value of `.devflow/config.json` as an excluded file;
- credentials, token names/values, environment values, user names, machine names, host-specific absolute paths, or caches;
- executable instructions, URLs to fetch, or arbitrary deletion globs;
- hashes presented as signatures or proof of publisher authenticity.

Default location: `.devflow/installation.json`. The file is project-local and may be committed under the vendoring policy in the design document.

## 2. Encoding and size

- UTF-8 JSON, object at top level, no comments, no duplicate object keys anywhere in the document.
- Maximum 64 KiB file size. Maximum 2,000 file records. Maximum aggregate declared `size` 16 MiB.
- Unknown top-level keys are rejected, not preserved, to prevent silently ignored ownership directives.
- Unknown keys inside known objects are rejected.
- Arrays must have the documented element types; ordering of `files` must be ascending by normalized `path` with ordinal string comparison. Duplicate paths (exact or case-folded) are rejected.
- `sha256` and `distribution_sha256` are 64 lowercase hexadecimal characters. `source_commit` is 40 lowercase hexadecimal characters.
- No NaN/Infinity, numeric-string coercion, booleans used as integers, or localized timestamps.

## 3. Document shape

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

### 3.1 `schema`

Exactly `devflow.installation/v1`. Any other value, missing value, non-string value, or trailing variant is `INSTALL_SCHEMA_UNSUPPORTED`. No automatic migration or version downgrade.

### 3.2 `kit`

Required object with exactly `version`, `source_commit`, `distribution_sha256`.

- `version`: non-empty string, 1–64 characters, matching `^[0-9A-Za-z][0-9A-Za-z._+-]*$`; a release identifier, not a branch or path. It must equal the selected pinned release.
- `source_commit`: full lowercase 40-hex commit object selected for the installation. Abbreviated SHAs, branch names, tags without a resolved commit, and remote URLs are rejected.
- `distribution_sha256`: SHA-256 of the exact canonical bytes of the installed `distribution.json`. It must correspond to the selected release inventory and match the file's observed bytes during verification.

The tuple (`version`, `source_commit`, `distribution_sha256`) is the installation pin. It is only meaningful when the operator selected it from a trusted/reviewed source. The manifest cannot make an untrusted pin trustworthy.

### 3.3 `installed_at`

Required UTC RFC 3339 timestamp with seconds and `Z`: `YYYY-MM-DDTHH:MM:SSZ`. It is informational and never freshness/authorization proof.

### 3.4 `files[]`

Each record has exactly `path`, `role`, `sha256`, `size`.

- `path`: normalized project-relative POSIX path. It is relative to the project root, uses `/`, and is at most 512 characters. Empty path, absolute path, drive/UNC prefix, leading slash, backslash, NUL/control character, empty component, `.`/`..` component, component ending in dot or space, `.git` component, and reserved `.devflow/installation.json` / `.devflow/installation.pending.json` are rejected. Case-fold collisions are rejected during manifest and inventory validation.
- `role`: one of `launcher`, `tool`, `distribution_metadata`, `portable_skill`, `shared_reference`. It must match the selected distribution inventory entry for that exact path.
- `sha256`: exact lowercase SHA-256 of the installed file bytes. It must equal the trusted inventory value. For verification, it must also equal current file bytes.
- `size`: exact byte length as a non-negative integer. It must equal the trusted inventory value and current file length.

Role/path constraints:

| Role | Path constraint |
|---|---|
| `launcher` | exactly `.devflow/bin/devflow.py` |
| `tool` | begins `.devflow/kit/devflow/` and ends `.py` |
| `distribution_metadata` | exactly `.devflow/distribution.json` |
| `portable_skill` | begins `.claude/skills/devflow-` and contains a `SKILL.md`, `references/`, or `assets/` path component as defined by the inventory |
| `shared_reference` | begins `.claude/skills/_shared/references/` and ends `.md` |

The manifest may list only files in the selected release inventory, plus the single `.devflow/distribution.json` record governed by `kit.distribution_sha256` (the inventory cannot contain its own digest). It may not list `.devflow/config.json`, Task Manifests, task documents, repository settings, user Skills, empty directories, symlinks, devices, sockets, hard-link aliases, or Git metadata. The `distribution_metadata` record's `sha256` must equal `kit.distribution_sha256` and its observed bytes; it has no inventory row. It does not record directory ownership; directory creation/removal is derived only from listed files.

## 4. Validation procedure

Validation is fail-closed and performs no writes:

1. Read at most 64 KiB + 1 byte; larger is invalid. Parse strict JSON, rejecting duplicate keys at every depth.
2. Require an object and supported `schema`; otherwise `INSTALL_SCHEMA_UNSUPPORTED`.
3. Check exact required keys, types, limits, sorted/unique records, and glob-free paths.
4. Resolve the project root. Reject a root that is not a directory, traverses through a symlink/reparse point in a managed component, or cannot be safely contained.
5. Load the trusted distribution inventory for the declared pin, when available. Compare `kit.distribution_sha256` with the inventory bytes and every non-`distribution_metadata` manifest record with the corresponding inventory entry. The `distribution_metadata` record is checked against `kit.distribution_sha256` and observed bytes instead.
6. Verify each destination with `lstat`-equivalent checks: regular file, not symlink/reparse point, contained in the approved root, expected size and SHA-256.
7. Report a state per path: `verified`, `missing`, `modified`, `unsafe_type`, `unowned_or_unknown`, `inventory_missing`, or `unknown`.

A manifest with any schema/path/record error is not used for mutation. A file verification failure does not alter the manifest automatically.

## 5. Trust boundary and tamper detection

The manifest is a record, not a capability. The following are all required before a file is eligible for upgrade replacement or uninstall removal:

1. A valid supported v1 manifest.
2. A supported role/path and an exact entry in the trusted distribution inventory identified by the pin.
3. A safe project-relative destination with ordinary file type and containment.
4. Current size/hash equal to the trusted inventory. For upgrade, the prior trusted inventory for the installed version is also needed.

Writing a path into the manifest does not grant deletion rights. In particular, a hand-added record for a user file fails the inventory/role comparison and remains `unowned_or_unknown`.

Detectable without external truth:

- malformed/unknown schema; duplicate/malformed/traversal paths; role/path violations; duplicate or case-colliding records;
- records outside the selected inventory; wrong hashes/sizes versus a trustworthy inventory;
- missing directories/files, modified files, symlinks, unsafe types, or escaping components;
- a journal inconsistent with the manifest/disk state.

Not detectable without an independent baseline:

- a coordinated edit of the manifest, payload, and locally available inventory;
- replacement of the complete project-local kit with a different internally consistent set;
- who changed bytes or when.

v1 has no signature, trusted timestamp, remote attestation, database, or immutable local root. When only the project-local copy exists, Doctor reports `ownership_baseline_unverified` or `no_independent_baseline`, not “tampering detected.” A fresh install from an independently selected version/source revision and distribution digest provides the independent baseline; a locally edited manifest/pin is not one.

## 6. Outcomes and error codes

Manifest/validation errors are stable and safe:

| Code | Condition |
|---|---|
| `INSTALL_SCHEMA_UNSUPPORTED` | Missing/unsupported schema or unknown required-shape version |
| `INSTALL_MANIFEST_INVALID` | Malformed JSON, duplicate key, type/limit/record violation |
| `INSTALL_PATH_UNSAFE` | Absolute/traversal/symlink/special/escaping path |
| `INSTALL_INVENTORY_MISMATCH` | Manifest pin/record differs from trusted distribution inventory |
| `INSTALL_FILE_MODIFIED` | Owned path bytes/size differ from trusted inventory |
| `INSTALL_FILE_MISSING` | Expected path absent |
| `INSTALL_CONFLICT` | Unowned or incompatible path at a destination |
| `INSTALL_RECOVERY_REQUIRED` | Interrupted operation journal or inconsistent durable state |
| `INSTALL_SOURCE_UNVERIFIED` | No trustworthy pin/inventory for the selected release |

A valid manifest is not a success outcome. Operation-level `confirmed_success` requires post-operation verification of all requested files and metadata.

## 7. Evolution rules

- v1 readers accept only v1. An unknown future version is `INSTALL_SCHEMA_UNSUPPORTED`; never strip unknown fields and continue.
- Additive fields require a new schema version (for example v1.1) unless the design explicitly defines an optional field that old readers can safely ignore. v1 does not define such a field.
- A future migration must be an explicit, reviewed, dry-run tool operation. It may not silently rewrite a user's manifest.
- The Task Manifest schema is independent. No field or version rule is shared by implication.

## 8. Deterministic fixture expectations

The acceptance tests must include manifest documents that are valid, malformed, oversized, duplicate-keyed, wrong-schema, unknown-field, path-escaping, symlinked, case-colliding, hash-mismatched, inventory-mismatched, and journal-inconsistent. Each expected result must identify the safe error/state and prove no mutation. These are schema/local checks; they do not prove Claude Code discovery or A11/A17/A21 acceptance.
