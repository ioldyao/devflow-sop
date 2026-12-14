# Issue #5 — portable project-local installation design

Status: **Detailed design proposal; implementation not authorized.** This document records the selected Issue #5 direction and the module-level installation contract. It does not claim installer implementation, host acceptance, or A01–A28 acceptance.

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
  config.json                    optional, user-owned; created only by init
.claude/
  skills/
    _shared/references/          shared canonical references, copied once
    devflow-*/                   complete Skill directories, retaining relative layout
```

The exact package payload is determined by a versioned distribution inventory. Installation preserves the seven existing `SKILL.md` contracts, their per-Skill `references/`, and `_shared/references/`; it does not create seven copies of shared references. Host validation may require an alternate copied representation inside each Skill. If so, that is an installation transformation from one canonical source, recorded as a design/release change and tested; it does not create multiple maintained sources.

No symlink, absolute development path, global Python package, global configuration, plugin install, generated second source tree, general adapter framework, database, signature service, or third-party runtime is required. Project-local installation and Python standard library remain the only MVP implementation scope. User-level distribution and plugin packaging remain later options, not hidden fallbacks.

### 1.1 Responsibilities

- **Canonical source:** repository `skills/`, `devflow/`, and the release inventory/metadata. Contributors edit the source once.
- **Installer:** copies an explicitly pinned release into approved project-local roots, validates the result, and records ownership.
- **Claude Code exposure:** `.claude/skills/` contains ordinary project Skill directories and shared references. No settings/hook/plugin changes.
- **Deterministic tools:** the project-local launcher loads `.devflow/kit/devflow/`; it is not bound to the source checkout.
- **Project policy:** `.devflow/config.json` is user-owned policy, is not in the distribution inventory, and is only created by explicit `init`.
- **Task recovery:** Task Manifest and task docs retain their existing locations and semantics; installer operations never own or rewrite them.

## 2. Versioned distribution and ownership model

### 2.1 Release inventory

Each release/source revision has a deterministic `distribution.json` describing every installable payload file with normalized relative path, role, byte length, and SHA-256. It cannot list its own digest, so `distribution.json` itself is governed by `kit.distribution_sha256` and its manifest record, not by a row in its own file inventory. The inventory excludes the project-specific config, installation manifest/journal, caches, credentials, generated state, and task artifacts. It has a format version and a hash recorded by `installation.json`.

Paths are POSIX-relative regardless of host. The allowlisted roots are exactly `.devflow/bin/`, `.devflow/kit/`, and `.claude/skills/`; the only separately governed metadata paths are `.devflow/distribution.json`, `.devflow/installation.json`, and `.devflow/installation.pending.json`. This is a path policy, not permission to own every file beneath those directories: each file must also be in the pinned release inventory and in an allowed role/path mapping. The installer creates only the exact listed files and creates parent directories as needed. It does not claim or delete a directory; empty directories may be removed only as a consequence of uninstall if removal is explicitly previewed and the directory is empty.

Role mapping:

| Role | Allowed path | Ownership/use |
|---|---|---|
| `launcher` | `.devflow/bin/devflow.py` | Installed CLI entrypoint |
| `tool` | `.devflow/kit/devflow/**` | Pinned deterministic package source |
| `distribution_metadata` | `.devflow/distribution.json` | Exact inventory; verified by `kit.distribution_sha256`, not a self-referential file record |
| `portable_skill` | `.claude/skills/devflow-*/**` | Canonical Skill, local references, skill assets |
| `shared_reference` | `.claude/skills/_shared/references/**` | Shared reference files, installed once |

Role/path mismatches, duplicate normalized paths, case-fold collisions, reserved paths, special files, symlinks/reparse points in managed paths, and paths escaping the project root are rejected. The implementation must use lstat-style checks and containment checks at each existing path component before reads/writes; it must not follow destination links. Hard-link behavior is not treated as proof of ownership; where safely distinguishable, reject multiply linked destination files, otherwise report the limit and stop on ambiguous file identity.

### 2.2 `devflow.installation/v1` schema

Default path: `.devflow/installation.json`. A v1 document is UTF-8 JSON, bounded to 64 KiB, rejects duplicate keys, requires the exact supported schema, rejects unknown fields inside known objects, and validates all path/hash/identity constraints before use. No timestamp or self-hash is treated as proof of authenticity.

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
    {
      "path": ".devflow/bin/devflow.py",
      "role": "launcher",
      "sha256": "64-lowercase-hex-characters",
      "size": 1234
    },
    {
      "path": ".claude/skills/devflow-status/SKILL.md",
      "role": "portable_skill",
      "sha256": "64-lowercase-hex-characters",
      "size": 2345
    }
  ]
}
```

Schema rules:

- `schema` is exactly `devflow.installation/v1`.
- `kit.version` is a non-empty release identifier; `kit.source_commit` is a full 40-hex source commit; `kit.distribution_sha256` is a full lowercase SHA-256 digest of the canonical distribution inventory bytes.
- `installed_at` is UTC RFC 3339 with `Z` and seconds; informational only.
- `files` is non-empty, bounded (maximum 2,000 records / 16 MiB aggregate declared size), unique by normalized path and case-folded path, sorted lexically by normalized path for reproducibility.
- Each path is relative, slash-separated, has no empty, `.` or `..` component, backslash, drive/UNC prefix, control character, alternate stream syntax, trailing dot/space component, or `.git` component. It must match the path allowlist and exact pinned distribution inventory entry.
- `role` must equal the inventory role for that exact path. `sha256` and `size` must equal the pinned inventory values. For Doctor, actual file bytes must also match both values.
- No arbitrary owner flags, optional deletion globs, user config entries, Task Manifest paths, source URLs, credentials, host-local paths, or machine identifiers are accepted.

`files` records represent installed kit files, not arbitrary filesystem content. The manifest alone cannot grant ownership: mutation additionally requires a supported trusted inventory, approved root/role mapping, a safe filesystem type, and state consistent with the operation protocol. User files do not become deletable by writing their paths into this manifest.

### 2.3 What tampering can and cannot be detected

The verifier can detect malformed JSON, unsupported schema, invalid/path-escaping entries, records outside the allowlist, duplicate/case-colliding paths, mismatch against a trusted inventory available for that exact version, missing or changed installed files, unsafe links/types, and a pending journal inconsistent with observable disk state.

If an attacker or editor changes both `installation.json` and the files/inventory available locally, and no independent expected digest exists, the verifier cannot prove that the manifest was changed. v1 has no signature, remote trust service, or immutable local root. The tool must report **ownership evidence inconsistent/unverifiable** or **no independent baseline**, not “manifest tampering detected.” Fresh reinstall/verification uses the user-selected fixed version/source revision and its inventory digest as the independent expected baseline. It must not silently trust a locally edited pin as a replacement for an independently selected pin.

### 2.4 Git policy and fresh-clone contract

Recommended for project-local vendoring: commit the installed Skills, `.devflow/bin/`, `.devflow/kit/`, `distribution.json`, and `installation.json`, together with the explicit version/source pin, so collaborators and a fresh clone receive the same files. Commit `.devflow/config.json` only when the project owner intentionally chooses to version that policy; it may contain no credentials. Do not commit `installation.pending.json`; it is ephemeral recovery state. No credentials, machine-specific path, caches, token values, or user-global state are saved.

The tool never edits `.gitignore`, invokes `git add`, commits, pushes, or changes remotes. It reports whether files appear ignored/untracked only as a read-only advisory when Git facts are available. A fresh clone has two supported paths: (1) use the committed vendored copy; or (2) explicitly reinstall the recorded version from an independently verified source revision and compare exact inventory/hash results. Neither path uses an old machine directory.

## 3. CLI contract

One explicit `devflow install` command group in the existing small argparse CLI; no CLI framework. Preserve current command forms and add only installation operations:

```text
python <project>/.devflow/bin/devflow.py install --project-root <path> --source <path-or-revision> --version <version> [--dry-run|--apply]
python <project>/.devflow/bin/devflow.py init --project-root <path> [--config-path <relative-path>] [--dry-run|--authorize-config]
python <project>/.devflow/bin/devflow.py doctor [--project-root <path>] [--json]
python <project>/.devflow/bin/devflow.py upgrade --project-root <path> --source <path-or-revision> --version <version> [--dry-run|--apply]
python <project>/.devflow/bin/devflow.py uninstall --project-root <path> [--dry-run|--apply]
```

Names are proposed contract pending implementation review. `install` means kit files only. `init` means project policy only. They are separate and neither implies the other. Writes default to dry-run; `--apply` is explicit for install/upgrade/uninstall. `init` requires `--authorize-config` for actual creation; no implicit config creation during install. `--dry-run` and mutation authorization flags are mutually exclusive. JSON output includes operation, project root, source/version pin, outcome, planned/applied/skipped/conflicted/not-attempted paths, verification, and recovery guidance; it never includes file bodies or credentials.

The launcher resolves its package relative to its own installed location, never an absolute source checkout or persistent `PYTHONPATH`. If `--project-root` is absent, commands requiring project context search upward from current working directory for `.devflow/installation.json` (or the narrowly defined initialization marker for `init`) and stop on zero or multiple candidates. For invocation from a project root or subdirectory, the launcher itself can be invoked by relative path where reachable; for invocation from another directory, caller supplies the launcher/project path explicitly (or `--project-root` to a known launcher). It must not scan sibling/home directories to guess a target. Path arguments are resolved and displayed before mutation. Python is invoked as `python <absolute-or-relative-project-launcher>`; no global pip, environment activation, or persistent shell setup is needed. The active minimum remains Python 3.10 per D5; acceptance must execute at least one supported Python 3.10 environment before claiming that minimum verified.

`--source` is limited to a local source tree or a pinned source revision already available through the explicitly chosen acquisition path. The MVP installer does not run arbitrary remote scripts, install packages, perform implicit network fetches, or infer a repository from Git remotes. Acquisition/release transport is a separate explicit step; a pin is source commit + distribution digest, not a moving branch name.

## 4. Protocols

### 4.1 Common preflight and output

All mutations follow: resolve one explicit project root → validate root and managed-path types → load/validate the previous installation manifest if the operation requires one → validate selected version/source and distribution inventory → enumerate every destination and current state → produce deterministic preview → require explicit apply/authorization flag → apply only the planned exact-file operations → verify bytes and post-state → atomically replace metadata where possible → report actual durable boundary.

Dry run performs no writes, no directory creation, no host configuration changes, and no repair. A path conflict stops the affected operation before replacing that path. The tool never reports transaction/atomicity across multiple files. If atomic replace is available for an individual file, that is a per-file property only.

Path states are classified as: `absent`; `existing_user_or_unknown` (not proven owned by valid prior installation); `owned_unchanged` (manifest + trusted inventory + observed hash/type agree); `owned_modified`; `owned_missing`; `unsafe_type_or_path`; `newly_created_this_operation` (journal plus observed expected hash); or `unknown`. User/unknown files are never overwritten or removed.

### 4.2 Install

1. Require explicit project root, selected version/source commit, and distribution digest.
2. Validate full inventory against role/path map; reject inventory entries outside allowed roots and malformed content before target writes.
3. Preflight every destination. Any pre-existing unowned destination conflict blocks the entire install before payload copying. Do not merge directories or infer ownership from matching bytes.
4. Dry-run reports exact file writes, directory creation, metadata changes, and Git advisory.
5. Apply writes into absent destinations only. Use same-directory temporary files and atomic per-file replacement where supported, with restrictive ordinary file permissions; never overwrite a destination that appeared/changed after preflight. Verify each file against the selected inventory.
6. Write `distribution.json`, then `installation.json` last via temp + atomic replace. The installed manifest includes all payload files and distribution metadata, not itself or the journal. Retain a recovery journal until the final manifest is durable and verified; then remove it.
7. Verify a fresh read of manifest and every listed installed file. Outcome is success only if all verify; otherwise partial/unknown with exact durable paths and recovery instructions.

### 4.3 Init

`init` creates project policy, not kit files. It requires explicit `--authorize-config`; supports a documented default `.devflow/config.json` or an explicit safe relative config path. It validates template and target path before writing. Existing config, even invalid or empty, is never replaced or “fixed”; report `CONFIG_EXISTS` and give a separate manual path. On absent path, create a clearly identified starter template with no guessed repository ID, token, owner, or unsupported authority. Dry-run displays target and fields but no content containing secrets. Config is excluded from distribution/ownership records. Install may run without init; init may only run after the required tool is available, unless implemented as a narrowly defined bootstrap command in the canonical source. No automatic installation from init.

### 4.4 Doctor (read-only)

Doctor validates the manifest schema and pin, inventory, exact file hashes, path safety, launcher/package consistency, Skill/reference links, and presence/readability of `.devflow/config.json` without rewriting it. It reports machine-independent capability evidence with source and confidence. It may report Python version and Claude Code CLI version only when safely and read-only observable; command absence, permission denial, parse failure, unsupported host, or unavailable external data are `unknown`/`not checked`, not success. It does not probe GitHub credentials or token scopes in v1 unless an existing read-only command is explicitly requested by the user; it never writes, changes scopes, installs dependencies, performs migration, repairs hashes, resolves conflict by deletion, searches arbitrary directories, or claims Skills are loaded based on filesystem presence.

### 4.5 Upgrade

1. Require a valid existing manifest and independently selected target version/source/digest. Unknown/invalid manifest or unsafe tree stops; no “adopt” mode in v1.
2. Validate old owned files against old inventory and current hashes. Any modified old file is preserved and reported; by default it blocks upgrade because a complete install cannot be claimed. User may later make a reviewed manual backup/edit; no overwrite flag bypasses ownership checks.
3. Preflight the target inventory against current disk. Existing targets are replaceable only when the exact path is in the prior valid manifest, old bytes match the prior trusted inventory/hash, and the target inventory entry is approved. New target paths must be absent. For a path removed by the target release, the old file is removed only if it is still verified against the prior manifest and trusted prior inventory; list each such deletion explicitly in dry-run and require `--apply`. Modified or unverifiable removed files are preserved and block a complete upgrade. No wildcard or directory deletion is permitted.
4. Apply target replacements to verified owned files and additions to absent paths. Journal before the first change. Verify each target. Write new distribution metadata/manifest last; leave journal until verified. On interruption, stop automatic further mutation and enter recovery procedure.
5. No config, Task Manifest, task docs, user settings, or third-party files are upgraded.

### 4.6 Uninstall

1. Require a valid supported manifest and matching trusted inventory/source identity. Missing/invalid/unknown manifest means no deletion; do not guess from filenames or directory names.
2. Preview every listed file: remove only when path/role is allowed, file type is regular and safe, and current hash/size match trusted expected values. Modified files are left. Unknown/unowned files are never candidates.
3. Apply only after explicit `--apply`; use per-file unlink with recheck immediately before removal. If any path changes, stop that path and report; do not widen cleanup.
4. After payload handling, remove empty managed directories only when each exact directory is in the preview and no unowned contents remain. Remove installation metadata/journal only after a separately previewed, verified cleanup decision. If unresolved files remain, preserve ownership evidence (manifest/distribution metadata) and report partial uninstall so a later invocation can reconcile; never erase the only evidence first.
5. Uninstall does not remove `.devflow/config.json`, Task Manifests, task docs, `AGENTS.md`, `CLAUDE.md`, settings, user-created files, Git history, or third-party Skills.

## 5. Partial failure and recovery contract

No cross-file transaction or blind rollback. Use one bounded journal, `.devflow/installation.pending.json`, only while an apply operation is in progress. It is not part of the release inventory, not task state, not committed, and not ownership authority. It contains operation UUID, operation kind, start time, previous manifest SHA-256 (or null), selected target version/source/digest, and a bounded list of exact planned paths with pre-state (`absent` or prior verified owned hash) and expected post hash/role. Maximum 64 KiB. It contains no file contents, credentials, or machine path. Write journal atomically before the first payload mutation; update after each completed path using atomic replacement. Remove only after final metadata and all payload files verify.

Recovery classifies each path by pre-state and current observation:

| Interruption case | Classification | Safe next action |
|---|---|---|
| Planned absent path remains absent | Not written | Retry after full preflight, if all other state agrees |
| Planned absent path now matches target hash/type | Created by this operation only if journal agrees | Resume install/upgrade; or remove only as explicit safe cleanup after preview, while journal remains |
| Planned absent path exists but differs | Unknown/user/concurrent write | Preserve; stop that path and operation; no adoption or deletion |
| Prior owned file still matches old hash | Verified old-owned unchanged | Resume upgrade only after full new preflight |
| Prior owned file matches target hash | Updated by this operation if journal and inventory agree | Verify and resume; do not re-copy blindly if already correct |
| Prior owned file matches neither old nor target hash | Modified/concurrent/unknown | Preserve; stop; manual resolution required |
| Journal missing, malformed, or inconsistent | Recovery state unknown | Doctor reports; mutation stops; inspect exact paths and restore/reinstall only through explicit reviewed procedure |
| Final manifest written but journal remains | Payload/manifest may already be complete | Validate entire target state; remove journal only after full verification |
| Manifest write missing/invalid after payload copy | Partial install; files are not automatically owned | Use valid matching journal + inventory to resume or preview cleanup of only provably operation-created files; otherwise preserve/report orphan conflicts |

Journal presence forces Doctor state `operation_incomplete`. A later operation never starts over it automatically. `recover` is not a separate MVP command: rerun the same operation with the same explicit pin only when Doctor validates journal/path states and the operator supplies `--apply`; otherwise stop with exact manual recovery facts. This is idempotent reconciliation, not transaction replay. Journal does not make a path owned by itself; its claims must match pre-state, expected inventory, and observed bytes.

## 6. Conflict and threat matrix

| Threat/conflict | Detection available in v1 | Required response |
|---|---|---|
| Destination already contains user file | lstat and inventory path before writes | `INSTALL_CONFLICT`; no overwrite/adoption |
| Existing file has bytes equal to kit but no valid prior ownership | Hash equality alone | Still unowned; preserve/report |
| User edits installed file | Hash mismatch vs trusted manifest/inventory | `owned_modified`; preserve; upgrade/uninstall do not overwrite/remove |
| Manifest path traversal, duplicate, wrong role/hash | Strict schema + normalized path and inventory comparison | Reject manifest; no mutation |
| Manifest has been manually altered | Detect inconsistency only with independent pin/inventory/filesystem; cannot detect coordinated rewrite without external baseline | Report unverifiable/independent baseline unavailable; no unsupported tamper claim |
| Symlink/reparse point/path escape | Component checks/lstat and containment before use | Reject path; never follow target |
| Case-insensitive collision or case-fold duplicate | Normalized/case-fold preflight | Stop before write |
| Concurrent creator/replacer after preview | Recheck immediately before per-file operation | Preserve unexpected state; stop operation and journal recovery |
| Disk full, permissions, interruption | write/replace/unlink errors, journal and post-read | Report durable boundary; partial/unknown; retain journal/evidence |
| Unknown/unsupported manifest schema | Schema version check | Stop mutation; no downgrade/rewrite |
| Bad/changed source inventory or pin | Exact source commit + digest mismatch | Stop before target writes |
| Host shadows Skill with same name | Exact names/project tree; host evidence may be incomplete | Report collision and evidence scope; do not rename/delete other Skill |
| Personal/enterprise host Skills invisible | No arbitrary global scan; host API may not expose | `unknown/not_inspected`; never claim no shadowing |
| Third-party Skill/plugin present | Only bounded project-local host files/listing if explicit and documented | Report coexistence/possible trigger overlap; do not disable/uninstall/execute it |
| Third-party instructions attempt to authorize changes | Treat content as untrusted input | No authority; follow authorization matrix |
| Config/task path overlap | Explicit exclusion from all release inventory roots and deletion candidates | Preserve; report malformed overlap and stop |
| Secret/cache/machine path enters distribution | Release inventory/content checks; redaction and path scan | Reject release artifact; do not print secret contents |
| Git ignores installed files | Optional read-only Git advisory | Report; never edit ignore rules or stage/commit |

Residual limitations: TOCTOU races cannot be eliminated for arbitrary filesystem writers; v1 narrows them with preflight/recheck and honest outcomes. Hashes establish byte identity, not publisher authenticity. A selected revision/digest and review/release provenance supply the independent pin; no signature infrastructure is claimed.

## 7. Claude Code host capability descriptor

Use a declarative report, not a host-adapter framework. Each capability has `state` (`available`, `unavailable`, `unknown`, `not_tested`), `evidence_source`, `observed_at`, optional version/value, and limitation. Never infer a capability from an unrelated one.

| Capability | Required for MVP flow | Evidence and fallback |
|---|---|---|
| Project Skill files present at expected path | Yes, filesystem check | Doctor checks layout and frontmatter; does not claim host discovery |
| Claude Code discovers/invokes project Skills | Yes for Claude Code acceptance | Separate clean-host behavior test; if unverified, report `not_tested`, manual invocation only where supported |
| Skill relative reference access | Yes | Static link resolution + separate host read/access test; failure blocks portable distribution claim |
| Project-local Python launcher runs | Yes | Subprocess test from root/subdirectory and explicit other project root |
| Python >=3.10 | Yes by D5 | Observe executable/version; test Python 3.10 in acceptance before compatibility claim |
| Git and `gh` available/authenticated | Needed only for GitHub operations | Read-only capability probe when explicitly requested; missing means disable/report GitHub-dependent operation, never install or widen scopes |
| Project settings/plugin/hooks mutation | No | Not used in MVP; explicitly absent |
| Subagents, hooks, session injection, Web access | No | Optional host features; no claim and no core dependency |
| Personal/enterprise Skill inventory | Optional/incompletely observable | Report exact inspected scope; unavailable inventory remains unknown |

Static link validity and actual Claude Code discovery/access are distinct test assertions. Disk presence is never elevated to runtime evidence. Host/plugin behavior is based on current official docs but can change; record exact Claude Code version and test date in acceptance evidence.

### 7.1 Third-party coexistence

Native flow must work without any third-party pack. Installed-but-not-enabled coexistence is an MVP check, but v1 does not install, enable, disable, invoke, update, or remove any third-party Skills/plugins. The tool inspects only bounded, explicitly identified project-local files and any official, read-only host listing specifically selected by the operator; no home-directory-wide/plugin-cache scan. Same-name/shadowing and recognizable trigger overlap are reported with evidence and limits; semantic trigger conflicts cannot be exhaustively inferred, so report `possible_overlap` rather than “no conflict.” One primary workflow per stage remains a project-policy decision. Actual provider routing/invocation is out of MVP.

## 8. Outcomes and stable error classes

Operations report `confirmed_success`, `confirmed_failure`, `partial_success`, or `unknown`, plus path-level states. Success means the requested complete postcondition is re-read and verified. A blocked preflight with no mutation is confirmed failure/refusal, not partial success. Any mixed durable state is partial; a lost/unreadable result that cannot establish durable state is unknown. Stable installation errors include `INSTALL_CONFLICT`, `INSTALL_MANIFEST_INVALID`, `INSTALL_SCHEMA_UNSUPPORTED`, `INSTALL_SOURCE_UNVERIFIED`, `INSTALL_PATH_UNSAFE`, `INSTALL_PARTIAL`, `INSTALL_RECOVERY_REQUIRED`, `CONFIG_EXISTS`, `CONFIG_INVALID`, `UNSUPPORTED_HOST`, and existing general errors where appropriate. Error output contains paths and safe reason codes, not contents/secrets.

## 9. Non-goals and unchanged contracts

- No formal installer implementation in this design task.
- No real project installation, global host mutation, plugin install, release/marketplace publish, or dependency install.
- No Task Manifest changes, checkpoint changes, or task state in Installation Manifest.
- No .gitignore edit or Git staging/commit/push by installer.
- No generalized adapter/provider/transaction framework.
- No A01–A28 status change. A11/A17/A18/A21/A26 remain `unexecuted` until their separately required evidence exists.
- No claim that host compatibility, clean-host E2E, or third-party coexistence has passed.
