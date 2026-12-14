# Issue #5 — implementation plan

Status: **Design closeout approved 2026-12-14; implementation and P1–P8 safety closeout completed locally; independent review pending.** Design reviewed at `14e060cfd668d01797d60dacb388e4f54b67faed`. I1–I9 are implemented in the authorized project-local stdlib scope. Real-user projects, global host state, GitHub lifecycle writes, release, merge, and Issue #6 remain out of scope.

- Design: [`../specs/issue-5-portable-installation-design.md`](../specs/issue-5-portable-installation-design.md)
- Manifest/inventory schema: [`../specs/issue-5-installation-manifest-schema.md`](../specs/issue-5-installation-manifest-schema.md)
- Acceptance plan: [`../validation/issue-5-acceptance-plan.md`](../validation/issue-5-acceptance-plan.md)
- Requirements: [`../specs/product-requirements.md`](../specs/product-requirements.md), FR-12–FR-14.
- Issue: [#5](https://github.com/ioldyao/devflow-sop/issues/5)

## 1. Goal

Deliver a reproducible project-local install lifecycle using one canonical source tree, a generated copied distribution, centralized Python standard-library tools, and a minimal Claude Code project Skills exposure. Preserve existing `devflow/` boundaries, config validator, identity/capability modules, and argparse CLI. Add no general installer/adapter/transaction framework.

## 2. Risk and constraints

Semantic risk is **High**: install/upgrade/uninstall can overwrite or delete project files; partial failure affects ownership evidence; host-discovery claims can mislead. Keep all operations project-root scoped, dry-run-first, exact-file-based, and hash/inventory verified.

Hard constraints:

- No `.gitignore` edits, installer `git add/commit/push`, global settings, plugins, hooks, dependencies, or automatic network fetching.
- Do not own `.devflow/config.json`, Task Manifests, task docs, repository instructions, settings, or user Skills.
- No symlink/absolute development path as a required runtime mechanism.
- `install` and `init` are separate. Doctor is read-only. No pycache writes in the target from read-only commands.
- Preserve all A01–A28 statuses.
- Python 3.10 minimum remains the target; if unavailable, record the limitation.

## 3. Module boundaries

Keep each module focused; do not put the whole lifecycle in one file.

| Module | Responsibility |
|---|---|
| `devflow/distribution.py` | Canonical inventory serialization, build, verify, role/path policy, metadata/license checks. |
| `devflow/installation_manifest.py` | `devflow.installation/v1` parsing/validation and trusted-inventory comparison. |
| `devflow/installation_fs.py` | Project-root containment, lstat/type checks, no-clobber create, verified replace/unlink, hashing. |
| `devflow/installation_plan.py` | Path-state classification, operation planning, conflict/outcome structures. |
| `devflow/installation_apply.py` | Journal, install/upgrade/uninstall execution and post-verification. |
| `devflow/installation_doctor.py` | Local Doctor, online Doctor reuse, capability/report assembly. |
| `devflow/launcher.py` | Canonical source for the copied `.devflow/bin/devflow.py` launcher; version gate and path resolution. |
| `devflow/cli.py` | Thin argparse wiring only. |
| `devflow/config.py`, `identity.py`, `capabilities.py`, `transport.py` | Reused unchanged for init/doctor online. No second schema or GitHub probe. |

Tests stay in focused files (`tests/test_installation_*.py`) with fixtures and failure injection. No production dependency.

## 4. Sequence

### Task 1 — Design closeout

Revise design/schema/plan/acceptance for I1–I9; commit separately. Exit: no unresolved ownership/data-safety decision; implementation authorization remains valid.

### Task 2 — Distribution inventory and builder

Implement `devflow.distribution/v1`, deterministic serialization, `distribution build/verify`, role/path policy, required files, license/notice/metadata, forbidden content, duplicate/case collisions. The builder copies canonical `devflow/`, launcher source, seven Skills, `_shared/references/`, LICENSE, and notices into installed-relative paths; it writes the inventory last. Support two fixture versions.

**Tests:** valid build/verify; malformed/duplicate/oversized/unknown schema; missing/extra/wrong-role files; path traversal/symlink/special/hard-link; hash/size mismatch; source/version pin mismatch; secret/cache/machine-path rejection; no self-hash cycle; deterministic byte-for-byte rebuild.

### Task 3 — Manifest validation and independent baseline

Implement `devflow.installation/v1` and trusted-inventory comparison. Add explicit `--prior-source`/`--prior-inventory` support. Doctor distinguishes local consistency from independent baseline.

**Tests:** schema/shape/path/role/hash/size/order/case; metadata record vs digest; hand-added user path; prior baseline match/mismatch/missing/project-local scope; no mutation on refusal.

### Task 4 — Launcher and project-root contract

Implement the canonical launcher, version gate, `sys.dont_write_bytecode = True`, package-relative import, and root resolution. Ensure it works from project root, subdirectories, explicit `--project-root`, and another working directory when given the launcher path. No source checkout or persistent `PYTHONPATH`.

**Tests:** subprocess from root/subdir/explicit target; spaces/non-ASCII paths; no installation manifest; ambiguous/no root; missing/broken package; Python below minimum; no pycache in project; existing identity/safety flags not overridden.

### Task 5 — Doctor local and online

Local Doctor: manifest/inventory/files/links/config/journal/capability states. `--online` reuses existing `resolve_identity`, auth evidence, `discover_capabilities`, config validation, authority/board report; read-only only.

**Tests:** valid/drift/missing/unsafe/journal states; local consistency vs independent baseline; no writes; no pycache; online missing/unauthorized/unsupported/unknown/not-tested; config unchanged; no scope changes.

### Task 6 — Install dry-run/apply and no-clobber

Implement full preflight and deterministic preview, true no-clobber creation, journal, metadata/manifest last-write, verification, same-pin idempotence.

**Tests:** dry-run zero writes; unowned conflict blocks before payload; identical-bytes unowned not adopted; no-clobber failure when target appears after preflight; partial after each write; manifest-last failure; invalid journal; concurrent change; disk/permission errors; no blind rollback; no pycache.

### Task 7 — Explicit init

Template mode writes only an incomplete template and reports `initialized: false`. Configured mode uses read-only repository identity facts and the existing validator; never guesses ID/branch/authority; never writes GitHub state; never overwrites any existing config.

**Tests:** no implicit init during install; template missing fields; configured valid/invalid/mismatch; existing valid/invalid/empty config byte-identical; unsafe path; no network in template mode; no labels/fields/projects/status writes.

### Task 8 — Upgrade and uninstall

Upgrade requires explicit target and prior baseline; replaces only verified owned files, creates absent paths, deletes obsolete owned paths only when individually previewed and verified. Uninstall requires explicit prior baseline and verified owned files; preserves modified/unknown files and evidence. Both use rechecks and bounded journals.

**Tests:** idempotent upgrade; additions/replacements/removals; modified/unowned/missing cases; obsolete deletion preview; partial upgrade/uninstall; stale/malformed journal; retained ownership evidence; empty/non-empty dirs; config/task/user files untouched; residual TOCTOU documented.

### Task 9 — Skills invocation and shared reference

Add `skills/_shared/references/tool-invocation.md`; update the seven Skills' command examples/reference lists to the installed launcher, preserving their contracts. Keep one canonical source; no second Skills tree. Static tests check commands, links, frontmatter, and install layout.

**Tests:** all Skills reference the invocation contract; installed links resolve; no host-only frontmatter; no duplicated shared references; canonical source still runs via `python3 -m devflow`.

### Task 10 — Documentation, evidence, and review

Add installation docs/design evidence. Update README English/Chinese only after actual evidence; no unsupported compatibility claims. Run compileall, full unittest, link/secret/diff checks, temporary-project and fresh-clone tests, subprocess launcher tests, Python/Claude Code host checks where safely available. Record exact commands/results/limitations. Commit/push/Draft PR; update Issue #5 snapshot. Stop for independent final review and integration authorization.

## 5. Rollback and recovery

- Tests use isolated temporary directories only; never a real user project.
- Installer recovery follows the journal matrix; preserve ambiguous files/evidence, no broad cleanup/rollback.
- If implementation exposes a new ownership/trust boundary, stop and return to design review.

## 6. Completion gate

Implementation is complete for this task only when exact-HEAD tests, temporary-project lifecycle, launcher subprocess, fresh-clone/pin behavior, Skills/link checks, and any available Python/Claude Code checks are recorded with limitations. Full clean-host E2E and A01–A28 updates remain separate Issue #6/final acceptance work.

## 7. P1–P8 safety closeout

| ID | Implementation |
|---|---|
| P1 | `distribution build` requires Git repository root and `HEAD == --source-commit`; reads the exact commit tree; `--allow-dirty` removed. |
| P2 | `install` refuses different pins/incomplete states and returns a verified no-op only for a fully verified same-pin installation; prior manifests are inventory-validated. |
| P3 | Metadata paths use the same containment/symlink/hard-link policy; journal and first manifest use no-clobber publication; manifest updates require observed prior bytes. |
| P4 | `--resume-journal` validates same operation/pin/previous manifest/path facts; skips re-verified completions, continues only valid planned entries, stops on attempted/unknown. |
| P5 | `--distribution-sha256` independently pins verify/install/upgrade; prior inventory and manifest records/digests must agree. |
| P6 | Git tree extraction rejects symlinks, gitlinks, special files, and paths outside the payload allowlist; no working-tree `copytree`. |
| P7 | Interrupted operations retain already-applied paths and report unknown/not-attempted paths. |
| P8 | Uninstall removes only previewed empty directories; no extra `.devflow` removal. |

Regression coverage: wrong/nonexistent HEAD, dirty-worktree exclusion, source symlink, install-over-existing-version, malicious manifest, expected digest mismatch, journal resume for install/upgrade/uninstall, symlinked metadata, post-preflight manifest appearance, partial applied reporting, and uninstall directory scope.
