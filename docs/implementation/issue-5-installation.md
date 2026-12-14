# Issue #5 — project-local installation implementation

Status: **implemented locally; independent final review pending.** Implementation and P1–P8 safety commit: `965468a1657fa6e098b55d3c0b97d65849a6c144`. No real-user project installation, global host mutation, plugin installation, GitHub lifecycle write, release, merge, or Issue #6 work was performed.

- Design: [`../specs/issue-5-portable-installation-design.md`](../specs/issue-5-portable-installation-design.md)
- Schemas: [`../specs/issue-5-installation-manifest-schema.md`](../specs/issue-5-installation-manifest-schema.md)
- Plan: [`../plans/issue-5-implementation-plan.md`](../plans/issue-5-implementation-plan.md)
- Acceptance: [`../validation/issue-5-acceptance-plan.md`](../validation/issue-5-acceptance-plan.md)
- Evidence: [`../evidence/issue-5/README.md`](../evidence/issue-5/README.md)

## Modules

| Module | Responsibility |
|---|---|
| `devflow/installation_contract.py` | Path/role policy, strict JSON, canonical bytes, digests |
| `devflow/distribution.py` | `devflow.distribution/v1` build/verify, installed-tree verify, prior inventory |
| `devflow/installation_manifest.py` | `devflow.installation/v1` validation and ownership records |
| `devflow/installation_fs.py` | Containment/lstat checks, no-clobber create, verified replace/unlink |
| `devflow/installation_plan.py` | Dry-run plans for install/upgrade/uninstall |
| `devflow/installation_apply.py` | Bounded journal, apply/outcome, recovery inspection |
| `devflow/installation_doctor.py` | Local and explicit online read-only Doctor |
| `devflow/installation_init.py` | Template vs configured init using the existing validator/identity |
| `devflow/bin_launcher.py` | Canonical source for `.devflow/bin/devflow.py` |
| `devflow/installation_cli.py` | Thin argparse wiring |
| `skills/_shared/references/tool-invocation.md` | One installed/source invocation contract |

## Behavior summary

- `install` copies an explicitly pinned local distribution, refuses unowned destinations, creates files with no-clobber semantics, writes metadata/manifest last, and verifies the result.
- `init` is separate from install. Template mode is explicitly incomplete; configured mode uses read-only repository identity facts and the existing config validator; existing config is never overwritten.
- `doctor` is local/read-only by default; `--online` reuses existing identity/auth/capability modules read-only; `--baseline` can verify an explicit independent inventory.
- `upgrade` requires target and prior baseline, replaces only verified owned files, creates absent paths, and removes obsolete owned files only after verified preview.
- `uninstall` removes only verified owned payload; modified files and ownership evidence are preserved.
- The journal distinguishes `planned`, `attempted`, `created_confirmed`, `replaced_confirmed`, `deleted_confirmed`, `conflict`, and `unknown`; a plan plus a matching hash is never ownership proof.
- The launcher disables bytecode writes and resolves the installed package relative to its own location.

## Verification

Full `python3 -m compileall -q devflow tests` and `python3 -m unittest discover -s tests -v`: **473 tests passed** on Python 3.13.5. Isolated lifecycle and failure-injection evidence is in [`../evidence/issue-5/`](../evidence/issue-5/README.md).

Not verified: Python 3.10 (not installed), full clean-host flow, real GitHub lifecycle E2E, actual third-party plugin coexistence, board activation/observation, and A01–A28 acceptance. One isolated Claude Code project Skill discovery/reference probe is recorded; it is not a general host-compatibility claim.

A01–A28 statuses remain unchanged.

## P1–P8 safety closeout

- Distribution builds read the exact Git `HEAD` tree and require `--source-commit == HEAD`; dirty/untracked payload changes are excluded; `--allow-dirty` is gone.
- Source extraction rejects symlinks, gitlinks, special files, and outside-allowlist paths.
- `install` no longer replaces prior versions; different pins must use `upgrade`, and same-pin complete installs are verified no-ops.
- Metadata paths and parents are checked for containment, symlinks/reparse points, and hard links; first manifest publication is no-clobber.
- `--resume-journal` provides bounded same-operation/same-pin recovery; install, upgrade, and uninstall support journal-only completion after full re-verification; attempted/unknown entries remain blocked for manual resolution.
- Journal entries cannot name distribution metadata or duplicate a path; journal writes require the observed prior bytes, so an externally changed journal stops the operation.
- `--distribution-sha256` provides an independent digest pin.
- Partial reports retain applied, unknown, and not-attempted paths plus the metadata boundary.
- Uninstall removes only previewed verified owned files. Directories, including empty managed directories and `.devflow`, are preserved; the report says `directories_preserved: true`.

Evidence is under [`../evidence/issue-5/`](../evidence/issue-5/README.md).
