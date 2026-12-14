# Issue #5 — implementation plan (proposal)

Status: **Plan only; no installer implementation authorized by this document.** This plan follows the selected Issue #5 design. Production code, real-project installation, host configuration changes, release, and merge are out of scope until separate review and authorization.

- Design: [`../specs/issue-5-portable-installation-design.md`](../specs/issue-5-portable-installation-design.md)
- Manifest schema: [`../specs/issue-5-installation-manifest-schema.md`](../specs/issue-5-installation-manifest-schema.md)
- Acceptance plan: [`../validation/issue-5-acceptance-plan.md`](../validation/issue-5-acceptance-plan.md)
- Requirements: [`../specs/product-requirements.md`](../specs/product-requirements.md), FR-12–FR-14.
- Issue: [#5](https://github.com/ioldyao/devflow-sop/issues/5)

## 1. Goal

Implement a project-local reproducible install lifecycle using one canonical source tree, a copied vendored distribution, centralized Python standard-library tools, and a minimal Claude Code project Skills exposure. Preserve the existing `devflow/` core boundaries and argparse CLI; add no general installer/adapter/transaction framework.

## 2. Risk and constraints

Semantic risk is **High**: install/upgrade/uninstall can overwrite or delete project files; partial failure affects ownership state; host-discovery claims can be misleading. Keep all operations project-root scoped, dry-run-first, exact-file-based, and hash/inventory verified. Obtain design approval and separate implementation authorization before executing this plan.

Hard constraints:

- No `.gitignore` edits, `git add/commit/push`, global settings, plugins, hooks, dependencies, or automatic network fetching.
- Do not own `.devflow/config.json`, Task Manifests, task docs, repository instructions, settings, or user Skills.
- No symlink/absolute development path as required runtime mechanism.
- Preserve all A01–A28 statuses until evidence is separately accepted.
- Python 3.10 minimum remains the target, but it is not verified until run on Python 3.10.

## 3. Proposed sequence

### Task 0 — Design gate and exact inventory contract

Review the Issue #5 design, schema, threat matrix, recovery matrix, and acceptance plan. Resolve any ambiguity in path roles, version acquisition/pinning, launcher invocation, and removed-file upgrade behavior. Freeze the canonical distribution inventory format and file allowlist before implementing writers.

**Exit:** independently reviewed design; explicit implementation authorization; no unresolved ownership rule.

### Task 1 — Pure distribution and manifest validation

Add focused standard-library validation modules (likely `devflow/installation.py` and a manifest-validation unit if cohesion warrants) for `distribution.json` and `devflow.installation/v1`: strict JSON duplicate-key rejection, limits, normalized/case-fold unique paths, role/path allowlist, full commit/hash syntax, exact inventory matching, and safe path/type inspection. Keep validation read-only and separately testable.

**Tests:** valid fixture; malformed/duplicate/oversized/unknown schema/unknown key; path traversal/absolute/drive/backslash/control/case collision; role mismatch; inventory/pin mismatch; hash/size mismatch; symlink/reparse/special-file rejection; no mutation on all refusals.

### Task 2 — Project-root and local launcher boundary

Implement narrowly scoped root resolution and `.devflow/bin/devflow.py` launcher behavior. Resolve installed package relative to launcher; run from project root, nested directory, and explicit other project target without `PYTHONPATH` or source-checkout access. No broad filesystem scans. Validate argument combinations and show resolved target before apply.

**Tests:** root/subdirectory/explicit-target invocation, ambiguous/no project root, path with spaces/non-ASCII, missing Python/package, unsupported Python version, source tree unavailable after install.

### Task 3 — Read-only Doctor and capability descriptor

Add `doctor` report over installation manifest/inventory/files/links/config presence and safe local Python/Claude CLI facts. Ensure unavailable/incomplete host evidence is `unknown`/`not_tested`. Do not perform GitHub mutations, scope changes, repair, scans outside bounded paths, or arbitrary Skill/plugin discovery.

**Tests:** each capability state; hash drift; missing files; bad links; config left unchanged; fake host CLI absence/error/version; output redaction and non-echo.

### Task 4 — Install dry run, then apply/recovery journal

Build complete preflight and deterministic preview first. Implement exact absent-path copies, per-file no-clobber rechecks, per-file atomic temp/replace, bounded pending journal, inventory verification, and final manifest write. Include failure injection at each write/replace/verification boundary. Journal never grants ownership alone; reconcile only when pre-state/journal/inventory/current bytes agree.

**Tests:** conflict-before-write, matching bytes but unowned, partial after each file, manifest last-write failure, lost/invalid journal, concurrent replacement, disk/permission errors, safe retry, no blind rollback, no stale journal deletion.

### Task 5 — Explicit config initialization

Implement separate `init` command with default/explicit safe config path, dry-run, and explicit `--authorize-config`. Existing files are never overwritten, repaired, migrated, or adopted. Keep config outside release inventory and ownership manifest.

**Tests:** no implicit init during install; missing template identity fields; existing valid/invalid/empty config remains byte-identical; unsafe path refusal; explicit creation and repeat behavior.

### Task 6 — Upgrade and uninstall

Implement dry-run-first operations with valid prior manifest, prior and target trusted inventories, and exact-file list. Upgrade replaces only unchanged prior-owned paths and creates only absent paths; obsolete prior-owned files may be deleted only when individually previewed and their prior hash/inventory still verify. Modified/unverifiable obsolete files are preserved and block complete success. Uninstall removes only verified owned payload; preserve modified/unknown files and metadata evidence while leftovers remain. Use rechecks before each unlink/replace.

**Tests:** idempotent upgrade; target additions/replacements/removals; modified owned file; unowned collision; modified manifest; unknown schema; partial upgrade/uninstall; retry after verified partial state; explicit deletion preview; empty/non-empty dirs; config/task/user files untouched.

### Task 7 — Skill distribution and Claude Code host checks

Create release inventory entries from the canonical `skills/` tree preserving `.claude/skills/devflow-*`, local references and one `_shared/references/`. Confirm portable frontmatter and static relative links. Do not edit canonical Skills to add host-only fields unless separately approved. Add clean-host Claude Code tests for discovery and reference access; capture exact host version, model/context, prompt, observable result, and limitations.

Static path/link tests do not substitute for actual host invocation. If host constraints require materialized per-Skill reference copies, design one deterministic copy transformation from canonical source, then test parity and uninstall ownership before implementing it.

### Task 8 — Contract integration, docs, and review

Run compileall, unit suite, static Skill contracts, installation fixtures/failure matrix, and exact-diff/path/secrets/link checks. Update README English and Chinese only after actual implementation/acceptance; do not claim installation or host compatibility before proof. Prepare independent review on exact commit. A11/A17/A18/A21/A26 remain unchanged absent formal acceptance evidence.

## 4. Expected file boundaries (implementation phase only)

Likely changes, subject to design review:

- `devflow/installation.py`: inventory/manifest validation, safe path inspection, operation planning, outcome structures.
- `devflow/cli.py`: small explicit `install`, `init`, `doctor`, `upgrade`, `uninstall` command parsing/dispatch; keep semantics in focused modules.
- `devflow/__main__.py` or a dedicated launcher source: Python version gate shared with project-local launcher.
- `devflow/errors.py`: stable installation/config error codes only as needed.
- `tests/test_installation.py`, fixtures and stateful filesystem failure injection.
- `tests/test_skill_contracts.py` additions for install-layout/link/inventory contract.
- `docs/implementation/` or release inventory generation only if the reviewed contract requires it; no second maintained Skill source.

No implementation changes are made by this plan itself.

## 5. Rollback and recovery

- Pre-implementation rollback is to stop; no user project has been touched.
- During authorized implementation, tests use temporary isolated directory trees only, never a real user project.
- Installer recovery follows the design journal matrix; do not use broad cleanup or restore commands. Preserve ambiguous paths and journal for review.
- If tests disclose a new ownership/trust boundary, stop implementation and return to design review rather than silently expanding scope.

## 6. Completion gate

Implementation is not complete until an independent reviewer examines exact source HEAD, deterministic tests pass, Python 3.10 execution is recorded, temporary project/fresh-clone tests pass, and Claude Code discovery/reference access evidence is captured. Full clean-host E2E and A01–A28 updates belong to the separately authorized Issue #6/final acceptance process, not this Issue #5 design plan.
