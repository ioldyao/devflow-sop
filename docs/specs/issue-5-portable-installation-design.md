# Issue #5 — portable project-local installation design

Status: **Design closeout for I1–I9; implementation authorized 2026-12-14.** Reviewed and approved at design HEAD `14e060cfd668d01797d60dacb388e4f54b67faed`. This revision records the nine requested design dispositions and the implementation scope. It does not claim host acceptance or A01–A28 acceptance.

- Requirements: [`product-requirements.md`](product-requirements.md), FR-12–FR-14.
- Architecture baseline: [`../architecture/overview.md`](../architecture/overview.md), installation and host capability sections.
- Acceptance baseline: [`../validation/acceptance.md`](../validation/acceptance.md); all A01–A28 statuses remain unchanged.
- Implementation plan: [`../plans/issue-5-implementation-plan.md`](../plans/issue-5-implementation-plan.md).
- Acceptance plan: [`../validation/issue-5-acceptance-plan.md`](../validation/issue-5-acceptance-plan.md).
- Agent Skills specification: <https://agentskills.io/specification> (consulted 2026-12-14).
- Claude Code Skills: <https://code.claude.com/docs/en/skills> (consulted 2026-12-14).
- Claude Code Plugins: <https://code.claude.com/docs/en/plugins> (consulted 2026-12-14).

## 1. Decision and scope

MVP distribution is **canonical portable source + project-local copied distribution + centralized deterministic tools**. The source repository `skills/` tree remains canonical. The installed distribution has:

```text
.devflow/
  bin/devflow.py                 project-local launcher
  kit/devflow/                   one Python package copy
  distribution.json              exact release file inventory and hashes
  installation.json              project ownership record
  installation.pending.json      bounded interrupted-operation journal, when needed
  LICENSE                        MIT license text
  THIRD_PARTY_NOTICES.md         distribution notices and upstream references
  METADATA.json                  version/source/license descriptor
  config.json                    optional, user-owned; created only by init
.claude/
  skills/
    _shared/references/          shared canonical references, copied once
    devflow-*/                   complete Skill directories, retaining relative layout
```

The exact package payload is determined by a versioned distribution inventory. Installation preserves the seven existing `SKILL.md` contracts, their per-Skill `references/`, and `_shared/references/`; it does not create seven copies of shared references. Host validation may require an alternate copied representation inside each Skill. If so, that is an installation transformation from one canonical source, recorded as a design/release change and tested; it does not create multiple maintained sources.

No symlink, absolute development path, global Python package, global configuration, plugin install, generated second source tree, general adapter framework, database, signature service, or third-party runtime is required. Project-local installation and Python standard library remain the only MVP implementation scope. User-level distribution and plugin packaging remain later options, not hidden fallbacks.

### 1.1 Responsibilities

- **Canonical source:** repository `skills/`, `devflow/`, `LICENSE`, and the distribution builder. Contributors edit the source once.
- **Distribution builder:** copies the exact canonical payload into a `dist/` tree, generates the inventory and metadata, and verifies the result. It is not another maintained source.
- **Installer:** copies an explicitly pinned distribution into approved project-local roots, validates the result, and records ownership.
- **Claude Code exposure:** `.claude/skills/` contains ordinary project Skill directories and shared references. No settings/hook/plugin changes.
- **Deterministic tools:** the project-local launcher loads `.devflow/kit/devflow/`; it is not bound to the source checkout.
- **Project policy:** `.devflow/config.json` is user-owned policy, is not in the distribution inventory, and is only created by explicit `init`.
- **Task recovery:** Task Manifest and task docs retain their existing locations and semantics; installer operations never own or rewrite them.

### 1.2 Portable tool invocation contract (I1)

There is one Skills contract and one set of canonical command semantics. The invocation prefix is resolved by environment, not by maintaining a second Skill copy:

1. In an installed project, use `python3 .devflow/bin/devflow.py <command>`. The launcher derives the project root from its own installed location (`<root>/.devflow/bin/devflow.py` → `<root>`); it does not use the current directory to infer the target.
2. In the canonical devflow-sop source checkout, use `python3 -m devflow <command>` from the source root, or an explicit path to the source tree. This development-only form is not required in an installed project.
3. If neither form is available, stop and report `TOOL_UNAVAILABLE`; do not invent a global command, activate a virtual environment, or set a permanent `PYTHONPATH`.

The shared reference [`../../skills/_shared/references/tool-invocation.md`](../../skills/_shared/references/tool-invocation.md) records this resolution. Existing Skills are updated only in their command examples and reference list; their judgment, authorization, evidence, and stage boundaries are unchanged. `--project-root` remains explicit and takes precedence; the launcher does not override an existing repository identity, policy, or safety check.

Invocation from a project root or nested directory works because the launcher path can be relative/absolute; from another working directory, the caller supplies the launcher path or `--project-root`. No home-directory, sibling-project, or global-PATH scan is performed. Subprocess acceptance tests execute the installed launcher, not merely verify that the file exists.

## 2. Versioned distribution and ownership model

### 2.1 `devflow.distribution/v1` inventory

A release distribution directory contains `distribution.json` plus the exact payload at installed relative paths. The inventory is deterministic UTF-8 JSON with `sort_keys=True`, compact separators `(",", ":")`, `ensure_ascii=False`, and a single trailing LF. Its SHA-256 is the distribution digest used by the Installation Manifest.

```json
{
  "schema": "devflow.distribution/v1",
  "version": "0.2.0",
  "source_commit": "0123456789abcdef0123456789abcdef01234567",
  "license": "MIT",
  "files": [
    {"path": ".claude/skills/devflow-status/SKILL.md", "role": "portable_skill", "sha256": "…", "size": 2345},
    {"path": ".devflow/LICENSE", "role": "license", "sha256": "…", "size": 1080},
    {"path": ".devflow/bin/devflow.py", "role": "launcher", "sha256": "…", "size": 1234}
  ]
}
```

Rules:

- `schema` is exactly `devflow.distribution/v1`; `version` and full `source_commit` are required and are the release pin.
- `files` is sorted by normalized `path`, unique by exact and case-folded path, bounded to 2,000 records / 16 MiB aggregate declared size, and contains only allowed roles.
- The inventory does not list itself. `distribution.json` is governed by the digest in the Installation Manifest and the distribution directory's own base hash; no self-hash is attempted.
- `distribution.json` must not list project config, installation manifests/journals, caches, credential/token-like content, task artifacts, Git metadata, symlinks, or files outside the approved roots. Credential scanning is pattern-based and is not a proof that no secret exists.
- The distribution builder refuses to build when the payload contains an unexpected path, a symlink/special file, a hidden path, a cache/credential-like extension, non-UTF-8 content, a known credential/token pattern, or a missing required root file. It records observed bytes, not a second source copy.

Role mapping:

| Role | Allowed path | Ownership/use |
|---|---|---|
| `launcher` | `.devflow/bin/devflow.py` | Installed CLI entrypoint |
| `tool` | `.devflow/kit/devflow/**` and ends `.py` | Pinned deterministic package source |
| `distribution_metadata` | `.devflow/distribution.json` | Verified by the distribution digest, not a self-record |
| `portable_skill` | `.claude/skills/devflow-*/**` and ends `.md` | Canonical Skill Markdown and local Markdown references |
| `shared_reference` | `.claude/skills/_shared/references/**` and ends `.md` | Shared reference files, installed once |
| `license` | `.devflow/LICENSE` | MIT license text |
| `notice` | `.devflow/THIRD_PARTY_NOTICES.md` | Attribution and upstream-notice text |
| `metadata` | `.devflow/METADATA.json` | Version/source/license descriptor |

Paths are POSIX-relative regardless of host. The only governed metadata paths are `.devflow/distribution.json`, `.devflow/installation.json`, and `.devflow/installation.pending.json`; these are not owned by inventory rows except `distribution.json`, which is a separately verified record. The installer creates only exact listed files and needed parent directories; it does not claim or delete a directory. Role/path mismatches, duplicate normalized paths, case-fold collisions, reserved paths, special files, symlinks/reparse points in managed paths, and paths escaping the project root are rejected. The implementation uses lstat-style checks and containment checks at every existing path component and does not follow destination links. Hard-link ambiguity is rejected or reported and stopped; it is never treated as ownership evidence.

### 2.2 `devflow.installation/v1` schema

Default path: `.devflow/installation.json`. A v1 document is UTF-8 JSON, bounded to 64 KiB, rejects duplicate keys, requires the exact supported schema, rejects unknown fields inside known objects, and validates path/hash/identity constraints before use. No timestamp or self-hash is proof of authenticity.

```json
{
  "schema": "devflow.installation/v1",
  "kit": {
    "version": "0.2.0",
    "source_commit": "0123456789abcdef0123456789abcdef01234567",
    "distribution_sha256": "64-lowercase-hex-characters"
  },
  "installed_at": "2026-12-14T12:00:00Z",
  "files": [
    {"path": ".devflow/bin/devflow.py", "role": "launcher", "sha256": "…", "size": 1234},
    {"path": ".claude/skills/devflow-status/SKILL.md", "role": "portable_skill", "sha256": "…", "size": 2345}
  ]
}
```

Schema rules: exactly `devflow.installation/v1`; `kit.version` is a 1–64 character release identifier matching `^[0-9A-Za-z][0-9A-Za-z._+-]*$`; `source_commit` is full lowercase 40-hex; `distribution_sha256` is lowercase SHA-256 of the exact `distribution.json` bytes; `installed_at` is UTC `YYYY-MM-DDTHH:MM:SSZ`; `files` is non-empty, sorted, unique by exact/case-folded path, at most 2,000 records / 16 MiB aggregate declared size. Each record has exactly `path`, `role`, lowercase `sha256`, non-negative integer `size`. Paths reject absolute/traversal/UNC/drive/backslash/control/`.`/`..`/trailing-dot-or-space/`.git`/reserved metadata forms and must match the role allowlist and inventory. `role`, `sha256`, and `size` must equal the inventory; the `distribution_metadata` record is checked against `kit.distribution_sha256` and observed bytes because the inventory cannot contain itself. No owner flags, deletion globs, config entries, Task Manifest paths, URLs, credentials, machine paths, or user files are accepted.

The manifest alone cannot grant ownership. Eligibility additionally requires a supported trusted inventory, approved root/role mapping, a safe filesystem type, and state consistent with the operation protocol. A hand-added path for a user file fails inventory/role comparison and remains `unowned_or_unknown`.

### 2.3 Independent baseline and tamper limits (I3)

The verifier can detect malformed/unsupported documents, path and role violations, duplicate/case collisions, inventory mismatches, missing/changed files, unsafe types, and journal/disk inconsistencies. It cannot detect a coordinated rewrite of the manifest, payload, and locally available inventory without an independent expected baseline. v1 has no signature service, trust database, immutable local root, or automatic network lookup. Doctor therefore reports two separate facts: `local_consistency` (`valid`/`invalid`/`missing`/`unknown`) and `independent_baseline` (`verified`/`unverified`/`not_available`), never “tampering detected” without external evidence.

Upgrade and uninstall require an explicit out-of-band prior baseline:

- `--prior-source <distribution-dir>`: a distribution directory containing an inventory whose version/source commit match the Installation Manifest; or
- `--prior-inventory <path>`: an inventory file used only for hashes and pin comparison.

They do not silently trust the project-local `.devflow/distribution.json` as an independent source. Passing the project-local path explicitly is allowed for local reconciliation but is reported as `baseline_scope: project_local`; it is not presented as independent authenticity. If neither baseline is supplied, mutation stops with `INSTALL_SOURCE_UNVERIFIED` and preserves all files. This is the operational path when the old source checkout is gone: obtain/retain the old inventory or distribution directory, then reconcile; do not guess from filenames or hashes alone.

### 2.4 Distribution build and pin bootstrap (I2)

The canonical source can produce an installable distribution without a released artifact:

```text
python3 -m devflow distribution build --root <source-root> --output <dist-dir> --version <version> --source-commit <40-hex>
python3 -m devflow distribution verify --root <dist-dir> --version <version> --source-commit <40-hex> [--distribution-sha256 <digest>]
```

`build` requires `--root` to be the Git repository root and `--source-commit` to equal the checked-out `HEAD`. It reads the exact blob tree via `git ls-tree`/`git cat-file`, rejects symlinks/gitlinks/special files and paths outside the approved payload allowlist, and never copies the working tree. Payload paths are limited to Python tools, Markdown Skills/references, `LICENSE`, and notices; hidden paths, non-UTF-8 content, and cache/credential-like extensions are refused. Payload file count and aggregate declared size are bounded before blob contents are read. Uncommitted or untracked payload changes cannot enter a fixed-revision distribution. The builder writes `METADATA.json` and the deterministic `distribution.json`, then runs the same verification used by install. It never downloads, executes remote scripts, publishes, or trusts a moving branch. `--allow-dirty` is removed; there is no dirty-build mode.

`verify` checks schema, path/role policy, hashes/sizes, forbidden content, required files, and that the inventory digest and source/version match the caller's pin. It does not prove the source commit on GitHub; that requires a separately authorized checkout/revision check.

### 2.5 Git policy and fresh-clone contract

Recommended for project-local vendoring: commit the installed Skills, `.devflow/bin/`, `.devflow/kit/`, `distribution.json`, `installation.json`, `LICENSE`, notices, and metadata, together with the explicit version/source pin, so collaborators and a fresh clone receive the same files. Commit `.devflow/config.json` only when the project owner intentionally chooses to version that policy; it may contain no credentials. Do not commit `installation.pending.json`; it is ephemeral recovery state. No credentials, machine-specific paths, caches, token values, or user-global state are saved.

The tool never edits `.gitignore`, invokes `git add`, commits, pushes, or changes remotes. It reports whether files appear ignored/untracked only as a read-only advisory when Git facts are available. A fresh clone has two supported paths: (1) use the committed vendored copy; or (2) explicitly rebuild/obtain the recorded version/source distribution and reinstall it, comparing exact inventory/hash results. Neither path uses an old machine directory or silently downloads `main`.

## 3. CLI contract

One explicit installation/distribution group in the existing small argparse CLI; no framework. Existing command forms remain unchanged.

```text
# canonical source bootstrap (no installed launcher yet)
python3 -m devflow distribution build --root <source-root> --output <dist-dir> --version <version> --source-commit <40-hex>
python3 -m devflow distribution verify --root <dist-dir> --version <version> --source-commit <40-hex> [--distribution-sha256 <digest>]
python3 -m devflow install --project-root <path> --source <dist-dir> --version <version> --source-commit <40-hex> [--distribution-sha256 <digest>] [--resume-journal] [--dry-run|--apply]

# installed project
python3 .devflow/bin/devflow.py init --project-root <path> [--template | --repository owner/name --integration-branch <branch> --lifecycle-authority native_status|labels --classification-mode native_fields|labels ...] [--dry-run|--authorize-config]
python3 .devflow/bin/devflow.py doctor [--project-root <path>] [--online] [--baseline <distribution.json>] [--json]
python3 .devflow/bin/devflow.py upgrade --project-root <path> --source <dist-dir> --version <version> --source-commit <40-hex> --prior-source <dist-dir>|--prior-inventory <path> [--distribution-sha256 <digest>] [--resume-journal] [--dry-run|--apply]
python3 .devflow/bin/devflow.py uninstall --project-root <path> --prior-source <dist-dir>|--prior-inventory <path> [--resume-journal] [--dry-run|--apply]
```

`install` means kit files only and is not an upgrade: an existing manifest must be the same verified pin (verified no-op) or the command refuses. `init` means project policy only; they are separate and neither implies the other. Install/upgrade/uninstall default to dry-run; `--apply` is explicit. `init` requires `--authorize-config` to write. `--dry-run` and mutation authorization flags are mutually exclusive. JSON output reports operation, project root, source/version pin, baseline scope, outcome, planned/applied/skipped/conflicted/not-attempted paths, local consistency, independent-baseline state, and recovery guidance; it never includes file bodies or credentials.

The launcher resolves its package relative to its installed location, never an absolute source checkout or persistent `PYTHONPATH`. When `--project-root` is absent, an installed command searches upward from the launcher's project root for `.devflow/installation.json` (not the current working directory alone) and stops on zero/multiple candidates. `--project-root` is explicit and takes precedence. Callers from another directory supply the launcher path or project root; no sibling/home scan. Python is invoked as `python3 <launcher>`; no global pip, environment activation, or permanent shell setup. Python 3.10 remains the D5 minimum; acceptance must execute a supported 3.10 environment before claiming that minimum verified.

`--source` is a local distribution directory (from the builder or an explicitly obtained pinned artifact). The MVP installer does not run remote scripts, install packages, perform implicit network fetches, or infer a repository from Git remotes. A pin is version + full source commit + inventory digest, never a moving branch.

## 4. Protocols

### 4.1 Common preflight and output

All mutations: resolve one explicit project root → validate root and managed-path types → load/validate prior manifest/baseline when required → validate selected distribution inventory → enumerate every destination/current state → produce a deterministic preview → require explicit apply/authorization → apply only exact planned file operations → verify bytes/post-state → write metadata last where possible → report the actual durable boundary. Dry run performs no writes, no directory creation, no host changes, and no repair. A conflict stops the affected operation before replacing that path. Multi-file atomicity is never claimed.

Path states: `absent`; `existing_user_or_unknown`; `owned_unchanged`; `owned_modified`; `owned_missing`; `unsafe_type_or_path`; `planned`; `attempted`; `created_confirmed`; `replaced_confirmed`; `deleted_confirmed`; `conflict`; `unknown`. Journal evidence is separate from manifest ownership; see §5.

Installation Manifest, Distribution Inventory, pending journal, and their temporary files use the same metadata-path policy as payload: exact approved paths, safe parent components, containment, and rejection of symlinks/reparse points/hard links before any write or read. A first Installation Manifest is published with true no-clobber semantics, not `os.replace` over a path that appeared after preflight. Manifest and journal updates require the observed prior bytes to match; a changed journal stops the operation instead of overwriting it. A symlinked `.devflow` or metadata target is refused before creating a journal or temp file.

### 4.2 Install

1. Require explicit project root, local distribution source, version, full source commit, and a valid inventory whose pin matches. Compute and display the inventory digest.
2. Preflight every destination and all parent components. Any pre-existing unowned destination conflict blocks the entire install before payload copying. Do not merge directories or infer ownership from matching bytes.
3. Dry-run reports exact file writes, directory creation, metadata changes, and Git advisory. No `__pycache__` or other runtime cache may be created in the target by dry-run; the launcher disables bytecode writes before importing the package.
4. Apply creates only absent destinations using a true no-clobber operation: same-directory temp file, fsync, then `os.link(temp, dest)` where supported (`FileExistsError` is a conflict), with a portable `O_CREAT|O_EXCL` fallback. An `exists` check followed by overwriting `os.replace` is not accepted as no-clobber for new files. On unsupported platforms/operations, refuse rather than weaken the guarantee.
5. Write `distribution.json`, then `installation.json` last via same-directory temp + replace. The manifest includes all payload files and the distribution metadata record (not itself/journal). Keep the journal until the final manifest and every listed file verify.
6. A fresh read verifies manifest, inventory, hashes/sizes, links, and launcher execution. Success requires all checks; otherwise report partial/unknown with exact durable paths and recovery guidance.
7. Reinstall of the same pin is idempotent: a fully verified existing installation is a verified no-op. A different pin or an incomplete/modified installation must use `upgrade`; `install` does not replace files or adopt unknown records.

### 4.3 Init (I6)

`init` creates policy, not kit files, and never overwrites an existing config (valid, invalid, or empty). It has two explicit modes:

- **Template:** `init --template --authorize-config` writes `.devflow/config.template.json` (or a supplied safe relative template path) with clearly marked placeholders and an incomplete status. It reports `initialized: false`, `template_created: true`, and the missing required fields. It does not claim the project is configured and does not write `.devflow/config.json`.
- **Configured:** `init --repository owner/name --integration-branch <branch> --lifecycle-authority ... --classification-mode ... --authorize-config` performs a read-only identity/capability lookup through the existing transport and `resolve_identity`, uses the observed repository ID/full name (not a guess), and validates the generated object with the existing `validate_config`. Missing repository facts, mismatched identity, or invalid authority/classification stop without writing. It does not create labels, fields, projects, or GitHub status changes.

The generated config uses the existing `devflow.project/v1` schema and existing validator; no second schema. `--integration-branch` must be explicit or come from the observed default branch; it is never inferred from a local branch. Board defaults and risk options follow existing validator defaults unless explicitly supplied. Config is excluded from inventory/ownership. Install may run without init; init does not install kit files.

### 4.4 Doctor (I7)

Default Doctor is read-only local inspection: manifest/schema/pin, local consistency, inventory/file hashes, safe paths/types, launcher/package consistency, Skill/reference links, config presence/validity, and the journal state. It reports `local_consistency`, `independent_baseline` (`verified`/`unverified`/`not_available`), and per-capability states `available`, `unavailable`, `unknown`, `not_tested`. It may read the Python version and Claude Code CLI version when safely observable; absence, permission failure, parse failure, unsupported host, or unavailable remote data remains unknown/not checked. It never repairs, migrates, overwrites, deletes, changes scopes, installs dependencies, or claims Skills are loaded from disk presence.

`doctor --online` adds an explicit read-only GitHub section, reusing existing `resolve_identity`, auth evidence, `discover_capabilities`, config validation, lifecycle/classification authority, and board available/verified reporting. It does not write GitHub state, create labels/fields/projects, widen permissions, or migrate authority. It reports `missing`, `unauthorized`, `unsupported`, `unknown`, and `not tested` distinctly. Without `--online`, no network call is made.

### 4.5 Upgrade

1. Require a valid existing manifest, an explicit target distribution pin, and an explicit `--prior-source`/`--prior-inventory` baseline (§2.3). Unknown/invalid manifest, missing baseline, or unsafe tree stops; no adopt mode.
2. Validate old owned files against the prior inventory and current hashes. Any modified old file is preserved and reported; a complete upgrade cannot be claimed. No overwrite flag bypasses ownership.
3. Preflight the target inventory. Replace an existing path only when it is in the prior manifest, old bytes match the prior inventory/hash, and the target inventory entry is approved. New targets must be absent. A path removed by the target release is deleted only when still verified against the prior baseline; list each deletion explicitly in dry-run and require `--apply`. Modified/unverifiable removals are preserved and block complete success. No wildcard/directory deletion.
4. Apply replacements to verified owned files and additions to absent paths. Journal before the first change; recheck type/path/hash immediately before each replacement and use temp + `os.replace` for a verified owned target. Residual TOCTOU remains between the final check and replace for concurrent writers; report that limit and never claim atomic no-clobber for replacement.
5. Verify each target, write new distribution metadata/manifest last, retain the journal until verified, then remove it. On interruption, stop automatic mutation and enter §5 recovery.
6. No config, Task Manifest, task docs, user settings, or third-party files are upgraded.

### 4.6 Uninstall

1. Require a valid supported manifest and an explicit prior baseline. Missing/invalid/unknown manifest or baseline means no deletion; do not guess from filenames/directories.
2. Preview every listed file: remove only when path/role is allowed, the file is a regular safe type, and current hash/size match the trusted baseline. Modified files are left. Unknown/unowned files are never candidates.
3. Apply only after `--apply`; recheck immediately before each unlink. A changed path stops that path and is reported; no widened cleanup. No cache directory is recursively removed.
4. Preview affected parent directories. The current implementation preserves all directories, including empty managed directories and `.devflow` (it never removes a directory recursively or otherwise); no previewed directory removal is claimed. Remove installation metadata/journal only after a separately previewed, verified cleanup decision. If unresolved files remain, preserve manifest/distribution evidence and report partial uninstall so a later explicit invocation can reconcile; never erase the only evidence first.
5. Uninstall does not remove `.devflow/config.json`, Task Manifests, task docs, `AGENTS.md`, `CLAUDE.md`, settings, user files, Git history, or third-party Skills.

## 5. Partial failure and recovery contract (I4)

No cross-file transaction or blind rollback. Use one bounded journal, `.devflow/installation.pending.json`, only during apply. It is not release inventory, task state, committed state, or ownership authority. It contains operation UUID, operation kind, start time, previous manifest SHA-256 (or null), target version/source/digest, and exact planned paths with action (`create`/`replace`/`delete`), pre-state (`absent` or prior verified owned hash), expected post hash/role, and lifecycle facts: `planned_at`, `attempt_started_at`, `completed_at`, and `observed_after`. Maximum 64 KiB; no file contents, credentials, or machine path. Write atomically before the first payload mutation and update after each observed outcome.

Facts are deliberately distinct:

- `planned`: the path is in the preview; no mutation evidence.
- `attempted`: the operation started; completion is not established.
- `created_confirmed`: a no-clobber create returned success, the file was written/verified, and the journal recorded that observed result after the fact.
- `replaced_confirmed`/`deleted_confirmed`: the verified owned operation returned success and was recorded.
- `conflict`: the destination does not match the plan/allowed pre-state.
- `unknown`: bytes exist but operation attribution cannot be established.

A plan plus a matching hash is **not** creation proof. If interruption occurs between create and the `created_confirmed` record, the file is `unknown` even if its bytes match the target; preserve it and stop. Only `created_confirmed` from a real completed operation may be treated as an operation-created candidate during recovery, and even then it must agree with the journal pin, expected inventory, and observed bytes. It never makes the file deletable outside a reviewed, previewed recovery or a completed install manifest.

Recovery classification:

| Interruption case | Classification | Safe next action |
|---|---|---|
| Planned absent path remains absent | `planned`/not written | Full preflight, then retry same pin |
| Planned absent path has target bytes but journal says only `attempted` or lacks a completion fact | `unknown`; attribution unproven | Preserve; stop; report manual facts; do not adopt/delete |
| Planned absent path has `created_confirmed` + matching bytes/pin | operation-created candidate | Resume same-pin install after full preflight, or preserve for explicit cleanup |
| Planned absent path exists but differs | `conflict`/unknown | Preserve; stop that path; no adoption/deletion |
| Prior owned path still matches old hash | verified old-owned | Resume only after full preflight |
| Prior owned path matches target hash and journal agrees | `replaced_confirmed` candidate | Verify and resume; do not re-copy blindly |
| Prior owned path matches neither | modified/concurrent/unknown | Preserve; manual resolution |
| Journal missing/malformed/inconsistent | recovery unknown | Doctor reports; mutation stops; restore/reinstall only explicit reviewed procedure |
| Manifest written, journal remains | possibly complete | Verify entire target; remove journal only after all files verify |
| Manifest missing/invalid after payload | partial; files not automatically owned | Resume only with `created_confirmed` evidence + matching inventory; otherwise preserve/report |

Journal presence makes Doctor report `operation_incomplete`. A later operation never starts over it automatically. Explicit recovery is `--resume-journal` with the same operation, same target pin, and `--apply`; it validates the journal schema, previous-manifest digest, target version/source/digest, every path/role/action/expected hash, and observed state. Completed entries whose current bytes still match are skipped; `planned` entries continue only if their pre-state still matches; `attempted`/`unknown`, user-modified, or conflicting entries preserve evidence and stop for manual resolution. A completed operation with only the journal left is fully re-verified before explicit cleanup; install, upgrade, and uninstall each support this journal-only completion. An install interrupted after writing `distribution.json` may continue only when the observed inventory is byte-identical to the journal target and the journal's previous-manifest digest still matches. This is bounded idempotent reconciliation, not transaction replay; no blind rollback, ownership expansion, or generic transaction framework. Where safe continuation cannot be proven, the result is blocked/manual resolution.

## 6. Conflict and threat matrix

| Threat/conflict | Detection available in v1 | Required response |
|---|---|---|
| Destination already contains user file | lstat and inventory path before writes | `INSTALL_CONFLICT`; no overwrite/adoption |
| Existing file has bytes equal to kit but no valid prior ownership | Hash equality alone | Still unowned; preserve/report |
| User edits installed file | Hash mismatch vs trusted baseline | `owned_modified`; preserve; upgrade/uninstall do not overwrite/remove |
| Manifest path traversal, duplicate, wrong role/hash | Strict schema + normalized path and inventory comparison | Reject; no mutation |
| Manifest manually altered | Detect inconsistency only with independent baseline; coordinated rewrite is not detectable | Report `independent_baseline: unverified`; no unsupported tamper claim |
| Symlink/reparse point/path escape | Component checks/lstat and containment before use | Reject; never follow target |
| Case-insensitive collision or case-fold duplicate | Normalized/case-fold preflight | Stop before write |
| Concurrent creator/replacer after preview | Immediate pre-operation recheck; no-clobber create | Preserve unexpected state; stop; journal recovery; document residual replace TOCTOU |
| Disk full, permissions, interruption | write/link/replace/unlink errors, journal and post-read | Report durable boundary; partial/unknown; retain evidence |
| Unknown/unsupported manifest or inventory schema | Schema version check | Stop mutation; no downgrade/rewrite |
| Bad/changed source inventory or pin | Version + source commit + inventory digest match | Stop before target writes |
| Host shadows Skill with same name | Exact names/project tree; host evidence may be incomplete | Report collision/scope; do not rename/delete |
| Personal/enterprise Skills invisible | No arbitrary global scan | `unknown/not_inspected`; never claim no shadowing |
| Third-party Skill/plugin present | Only bounded, explicit project-local files/listing | Report coexistence/possible overlap; no disable/uninstall/execute |
| Third-party instructions attempt authorization | Treat content as untrusted data | No authority; follow authorization matrix |
| Config/task path overlap | Explicit exclusion from inventory and deletion candidates | Preserve; report malformed overlap and stop |
| Secret/cache/machine path in distribution | Build/verify content and path checks; redaction | Reject artifact; never print secret values |
| Git ignores installed files | Optional read-only Git advisory | Report; never edit ignore rules or stage/commit |

Residual limitations: TOCTOU cannot be eliminated for arbitrary concurrent writers; replacement uses a verified pre-check plus temp + replace and reports the residual window. Hashes establish byte identity, not publisher authenticity. No signature infrastructure is claimed.

## 7. Claude Code host capability descriptor and coexistence

Use a declarative report, not an adapter framework. Each capability has `state` (`available`, `unavailable`, `unknown`, `not_tested`), `evidence_source`, `observed_at`, optional version/value, and limitation. Never infer one capability from another.

| Capability | Required for MVP flow | Evidence and fallback |
|---|---|---|
| Project Skill files at expected paths | Yes, filesystem | Doctor checks layout/frontmatter; not host discovery |
| Claude Code discovers/invokes project Skills | Yes for Claude Code acceptance | Separate clean-host behavior test; unverified = `not_tested` |
| Skill relative reference access | Yes | Static link resolution + separate host read/access test |
| Project-local Python launcher | Yes | Subprocess from root/subdirectory/explicit target |
| Python >=3.10 | Yes by D5 | Observe executable; test 3.10 before compatibility claim |
| Git/`gh` available/authenticated | Only GitHub operations | Read-only probe when requested; never install/widen scopes |
| Project settings/plugin/hooks mutation | No | Not used in MVP |
| Subagents/hooks/session injection/Web | No | Optional host features; no core dependency |
| Personal/enterprise Skill inventory | Optional/incompletely observable | Report scope; unavailable = unknown |

Static link validity and actual Claude Code discovery/access are distinct. Disk presence is never runtime evidence. Record exact Claude Code version and test date. Native flow must work with no third-party pack. Installed-but-not-enabled coexistence is report-only: no install/enable/disable/invoke/update/remove of third-party Skills/plugins, no home-directory-wide scan. Same-name/shadowing and recognizable trigger overlap are reported with scope/limits; semantic conflicts are `possible_overlap`, not “no conflict.” Actual provider routing is post-MVP.

## 8. Outcomes, init, and error classes

Operations report `confirmed_success`, `confirmed_failure`, `partial_success`, or `unknown`, plus path-level states. Success means every requested postcondition is re-read and verified. A blocked preflight with no mutation is confirmed failure/refusal. Mixed durable state is partial; unreadable/attributable state is unknown. Stable errors include `INSTALL_CONFLICT`, `INSTALL_MANIFEST_INVALID`, `INSTALL_SCHEMA_UNSUPPORTED`, `INSTALL_SOURCE_UNVERIFIED`, `INSTALL_PATH_UNSAFE`, `INSTALL_PARTIAL`, `INSTALL_RECOVERY_REQUIRED`, `INSTALL_JOURNAL_INVALID`, `INSTALL_METADATA_INVALID`, `CONFIG_EXISTS`, `CONFIG_INVALID`, `CONFIG_TEMPLATE_REQUIRED`, `TOOL_UNAVAILABLE`, `UNSUPPORTED_HOST`, and existing general errors where appropriate. Error output contains paths and safe reason codes, not file contents/secrets.

Init outcomes are separate: `template_created` (incomplete, `initialized: false`), `configured` (validated with existing `validate_config`, `initialized: true`), `refused_existing` (`CONFIG_EXISTS`), and `refused_invalid_input`. A template is never reported as initialized.

## 9. Non-goals and unchanged contracts

- No real-user-project installation, global host mutation, plugin install, Release/marketplace publish, or dependency install in this task.
- No Task Manifest changes, checkpoint changes, or task state in Installation Manifest.
- No `.gitignore` edit or Git staging/commit/push by the installer; no pycache creation in the target by read-only operations.
- No generalized adapter/provider/transaction framework, database, signature service, or package manager.
- No A01–A28 status change. A11/A17/A18/A21/A26 remain `unexecuted` until separately required evidence exists.
- No claim that Claude Code host compatibility, clean-host E2E, or third-party coexistence has passed.

## 10. I1–I9 disposition

| ID | Disposition |
|---|---|
| I1 | §1.2 and shared `tool-invocation.md`: one Skills contract; installed launcher vs source `python3 -m devflow`; no permanent PYTHONPATH or second Skills copy; actual subprocess tests. |
| I2 | §2.1/§2.4: `devflow.distribution/v1`, canonical bytes, `distribution build/verify`, explicit version + full source commit, no self-hash, no release dependency. |
| I3 | §2.3: local consistency vs independent baseline; explicit `--prior-source`/`--prior-inventory`; conservative stop when absent; no signature/network trust system. |
| I4 | §5: planned/attempted/created_confirmed/unknown/conflict facts; hash plus plan is not ownership; journal is not authority; no blind rollback. |
| I5 | §4.2/§4.5: true no-clobber create via link/O_EXCL; replace only verified owned paths with immediate recheck; residual TOCTOU documented; refuse rather than weaken. |
| I6 | §4.3: template vs configured init; existing validator/identity/transport reused; no guessed identity/branch/authority; no GitHub writes; existing config never overwritten. |
| I7 | §4.4: local Doctor plus explicit `--online` read-only reuse of identity/auth/capabilities/config; state distinctions. |
| I8 | §7 and acceptance plan: isolated host checks prioritized; limitations recorded; Issue #6 keeps full E2E. |
| I9 | §1/§2.1: LICENSE/notices/METADATA inventory roles; launcher disables bytecode writes; no cache ownership/recursive deletion; no `.gitignore` edits. |

## 11. P1–P8 review closure

| ID | Disposition |
|---|---|
| P1 | Distribution build requires repository-root Git `HEAD == --source-commit`, reads the exact commit tree, and rejects uncommitted/untracked payload changes; `--allow-dirty` removed. |
| P2 | `install` only creates absent paths or returns a fully verified same-pin no-op; different pins/incomplete states require `upgrade`; prior manifests are inventory-validated. |
| P3 | Metadata paths, parents, types, links, and hard links are validated before journal/temp/manifest writes; first manifest publication is no-clobber. |
| P4 | Explicit `--resume-journal` supports same-operation/same-pin reconciliation; completed entries are re-verified, planned entries continue only with matching pre-state, attempted/unknown stop. |
| P5 | Optional `--distribution-sha256` independently pins verify/install/upgrade; prior inventory/manifest version, revision, records, and canonical digest must agree. |
| P6 | Source payload comes from the Git tree, not `copytree`; symlinks, gitlinks, special files, and outside-allowlist paths are rejected. |
| P7 | Interrupted apply reports actual applied paths, unknown paths, and not-attempted paths; completed work is never discarded from the report. |
| P8 | Uninstall removes only previewed verified owned files and never removes directories; empty managed directories and `.devflow` are preserved, and the report states `directories_preserved: true`. |
