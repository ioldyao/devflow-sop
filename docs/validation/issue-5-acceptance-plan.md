# Issue #5 — acceptance plan (proposal)

Status: **Not executed.** This plan defines future evidence for the portable installation design. It does not change A01–A28 statuses, does not authorize implementation, and does not claim Claude Code or host compatibility.

- Design: [`../specs/issue-5-portable-installation-design.md`](../specs/issue-5-portable-installation-design.md)
- Manifest schema: [`../specs/issue-5-installation-manifest-schema.md`](../specs/issue-5-installation-manifest-schema.md)
- Implementation plan: [`../plans/issue-5-implementation-plan.md`](../plans/issue-5-implementation-plan.md)
- Baseline acceptance: [`acceptance.md`](acceptance.md)

## 1. Principles

- Evidence-based, exact-revision, and honest about scope. Report `passed`, `failed`, `blocked`, `unexecuted`, and `not verified` distinctly.
- Temporary isolated project trees are deterministic filesystem integration tests, not real user installations and not clean-host E2E.
- Static link/hash checks are not Claude Code discovery/access evidence.
- Python version evidence records the actual interpreter. Python 3.10 compatibility is not claimed until executed there.
- No test writes to a real user project, global host configuration, third-party Skills/plugins, or a public tracker. No test creates a GitHub test repository or performs remote writes.
- All fixture setup/cleanup is confined to new temporary directories with unique names; never clean another project’s directories or volumes.
- A01–A28 remain unchanged. A11/A17/A18/A21/A26 are referenced only as future relationship, not as a pass.

## 2. Evidence layers

| Layer | Prefix | Deterministic | Proves |
|---|---|---|---|
| Static design/document checks | D | Yes | Links, required content, no secrets, no unintended diff, A-status unchanged |
| Unit/schema | U | Yes | Manifest/inventory validation, path safety, output semantics |
| Temporary project filesystem | F | Yes | Real copy/hash/dry-run/install/upgrade/uninstall behavior in isolated dirs |
| Failure injection | X | Yes | Partial/unknown boundaries, journal recovery, no blind rollback |
| Fresh clone / version pin | C | Mostly deterministic setup | Reinstall or vendored copy reproduction without old machine state |
| Claude Code host behavior | H | No | Actual project Skill discovery/invocation/reference access on a clean host |
| Coexistence | K | No | Report-only behavior with bounded, explicitly identified third-party presence |
| Real clean-host E2E | E | No | Full MVP acceptance; Issue #6, not this plan |

## 3. Design-phase checks (this round)

| ID | Check | Pass condition |
|---|---|---|
| D-01 | Document links | Every relative Markdown link in Issue #5 documents resolves |
| D-02 | A-status preservation | `docs/validation/acceptance.md` A01–A28 table is byte-identical to baseline |
| D-03 | Scope/diff | Only authorized design/plan/tracker files changed; no production code, installer, or host settings |
| D-04 | Secret scan | No token, credential, private path, or machine-specific absolute path added |
| D-05 | Separation wording | Design consistently distinguishes Task Manifest, Installation Manifest, project config, and task docs |
| D-06 | No unsupported claims | Documents do not claim installer completion, host support, or A-scenario passes |

## 4. Schema and unit checks

| ID | Check | Expected |
|---|---|---|
| U-01 | Exact schema | `devflow.installation/v1` accepted; all others `INSTALL_SCHEMA_UNSUPPORTED` |
| U-02 | Strict JSON | Duplicate keys, NaN, malformed UTF-8/JSON, and oversize documents refused |
| U-03 | Required shape | Missing/extra top-level or nested fields refused; no silent preservation |
| U-04 | Pin syntax | Version, full commit, and distribution digest validated; abbreviations/branches/URLs refused |
| U-05 | File record order/duplicates | Unsorted, duplicate, and case-fold-colliding records refused |
| U-06 | Path safety | Absolute, traversal, drive/UNC, backslash, control, dot/space-ending component, `.git`, and reserved metadata paths refused |
| U-07 | Role mapping | Each role constrained to allowed paths; mismatch refused |
| U-08 | Inventory match | Manifest pin/path/role/hash/size must match trusted inventory exactly |
| U-09 | Limits | 64 KiB/2,000 records/16 MiB aggregate limits enforced without partial parsing |
| U-10 | Config exclusion | `.devflow/config.json`, Task Manifest, task docs, settings, and user files cannot enter ownership records |
| U-11 | Outcome semantics | `confirmed_success` requires complete post-verification; partial/unknown reported otherwise |
| U-12 | Error safety | Paths and reason codes only; no file contents, secrets, or credential values in errors |
| U-13 | Portable Skill frontmatter | Installed canonical Skills retain only Agent Skills portable fields |
| U-14 | Link contract | All seven Skills and `_shared/references/` static links resolve in the installed layout |
| U-15 | Journal bounds | Pending journal schema/size/path/state rules enforced; journal never alone grants ownership |

## 5. Temporary project filesystem scenarios

Create a fresh temporary directory containing a minimal project root. Copy fixture distributions from the canonical test fixture only. Never target a real checkout or user project.

| ID | Scenario | Expected |
|---|---|---|
| F-01 | Clean install dry run | Exact planned files listed; no writes, directories, or metadata created |
| F-02 | Clean install apply | Only inventory files created; manifest and distribution metadata last; all hashes verify |
| F-03 | Reinstall same version | Idempotent result or verified no-op; no duplicate ownership; no unrelated writes |
| F-04 | Existing unowned destination | `INSTALL_CONFLICT`; entire install stops before payload writes; file bytes unchanged |
| F-05 | Existing identical bytes, no prior ownership | Still unowned/conflict; not adopted or deletable |
| F-06 | User edits installed file | `INSTALL_FILE_MODIFIED`; upgrade/uninstall preserve it |
| F-07 | Missing installed file | Doctor reports missing; mutation stops or reports partial without inventing ownership |
| F-08 | Invalid/unknown manifest | Mutation refused; no repair, downgrade, or replacement |
| F-09 | Manifest with hand-added user path | Record rejected as inventory mismatch; user path preserved |
| F-10 | Manifest duplicates/case collisions | Refused before filesystem writes |
| F-11 | Symlink destination/parent | `INSTALL_PATH_UNSAFE`; target outside project never written |
| F-12 | Special file / hard-link ambiguity | Refused or reported unknown according to safe detectability; no clobber |
| F-13 | Config absent during install | No config created; install succeeds only for kit files |
| F-14 | Explicit init on absent path | Starter config created once, contains no guessed repository/token/authority |
| F-15 | Init on existing valid/invalid/empty config | `CONFIG_EXISTS`; byte-identical preservation |
| F-16 | Uninstall dry run | Exact removable list and preserved list; no writes |
| F-17 | Uninstall apply | Only verified owned files removed; modified/unowned/task/config/instructions preserved |
| F-18 | Uninstall with untrusted manifest | No deletion; evidence and files preserved |
| F-19 | Empty directory handling | Only previewed empty managed directories removed; non-empty/user directories intact |
| F-20 | Upgrade dry run | Exact replacements/additions/removals and preserved conflicts listed; no writes |
| F-21 | Upgrade apply | Verified prior-owned files replaced; absent additions created; obsolete files only per explicit verified preview |
| F-22 | Upgrade over modified owned file | Preservation/stop; no overwrite; outcome not success |
| F-23 | Upgrade target has new unowned collision | Conflict before that path; no adoption/overwrite |
| F-24 | Credentials/cache/machine path in inventory | Release validation rejects; no target writes and no secret output |
| F-25 | Invocation from project root/subdir/explicit other target | Launcher resolves installed package; no `PYTHONPATH`, source checkout, or home scan |
| F-26 | Ambiguous/no project root | Clear refusal; no guessed target |
| F-27 | Python below minimum | Clear version refusal before tool logic |
| F-28 | Git advisory only | Ignored/untracked installed files reported read-only; no `.gitignore`/stage/commit change |

## 6. Failure injection and recovery

Inject failure before/after each payload copy, metadata write, manifest replacement, journal update, verification, and unlink. Use isolated temporary roots.

| ID | Failure | Expected durable classification/recovery |
|---|---|---|
| X-01 | Stop before first write | `confirmed_failure`; no partial state; journal absent/clean |
| X-02 | Stop after some new files, before manifest | `partial_success`/`unknown`; journal lists exact planned states; new files not claimed as arbitrary user ownership |
| X-03 | Manifest write fails after payload | Recovery required; valid journal + inventory permits safe resume or previewed cleanup of only operation-created files |
| X-04 | Manifest succeeds, journal removal fails | Full verification possible; journal later removed only after complete verification |
| X-05 | Lost/corrupt/oversized journal | Mutation stops; Doctor reports recovery required/unknown; no broad deletion |
| X-06 | Concurrent replacement after preview | Per-file recheck detects; preserve unexpected bytes; stop; report durable boundary |
| X-07 | Disk full/permission error | Exact failed/succeeded/not-attempted paths; no blind rollback; evidence retained |
| X-08 | Interrupted upgrade after replacement | Old/target/new-unknown states distinguished; resume only when journal/inventory/bytes agree |
| X-09 | Interrupted uninstall with remaining files | Manifest/ownership evidence retained; remaining unowned/modified files reported; re-run reconciles safely |
| X-10 | Retry with different selected pin | Refused; same-pin/idempotent reconciliation only |
| X-11 | Journal path added to manifest by hand | Inventory/role rejection; never treated as ownership |
| X-12 | Verification unavailable after write | `unknown`, not success; retain evidence; no cleanup guess |

No test may claim cross-file atomicity, automatic rollback, or complete recovery without verifying each listed path.

## 7. Fresh-clone and version-pin scenarios

Use a new temporary Git repository/clone pair containing only the installed project state. Do not use a real remote or user repository.

| ID | Scenario | Expected |
|---|---|---|
| C-01 | Commit vendored distribution, clone fresh | Same files, manifest, and hashes; Doctor verifies without original machine directory |
| C-02 | Fresh clone reinstall from recorded version/source pin | Independently selected source produces exact inventory/hash match |
| C-03 | Pin unavailable | Explicit failure; no fallback to branch head/network guess/latest |
| C-04 | Locally edited manifest/pin | No independent baseline reported; mutation stops rather than trusting local edit |
| C-05 | Pending journal accidentally committed | Doctor reports stale/incomplete operation; never silently uses it |
| C-06 | Old machine launcher path absent | No dependency on it; project-local launcher/package works |
| C-07 | Config intentionally versioned vs not | Installer modifies neither; Doctor only reports presence/validity |
| C-08 | Task Manifest/task docs present | Installer/doctor/uninstall never own, rewrite, or remove them |

## 8. Claude Code host behavior scenarios

Only after separate implementation/installation authorization. Use a disposable project and a clean Claude Code host; record host version, model/context, exact prompt, files read, and observed output. Do not install third-party packs for the baseline.

| ID | Scenario | Expected |
|---|---|---|
| H-01 | Project root launch | Claude Code discovers seven project Skills from `.claude/skills/` |
| H-02 | Nested-directory launch within project | Discovery remains the documented project behavior; record actual observation, not assumption |
| H-03 | Skill invocation/trigger | Intended Skill is selected for a representative stage prompt |
| H-04 | Shared reference access | Invoked Skill can open `_shared/references/` and its local references |
| H-05 | Relative link integrity | All canonical links resolve in the installed host tree |
| H-06 | Unavailable/unknown host facts | Doctor reports unknown/not tested; no compatibility claim |
| H-07 | Personal/unknown Skill shadowing | Only bounded observable scope reported; absent evidence remains unknown |
| H-08 | Reinstall/reload | No duplicate/ambiguous Skill instances within project scope |

H-03/H-04 evidence is required before claiming Claude Code host validation. A disk/link test alone cannot satisfy these rows. H rows do not mark A11/A21 or A01 accepted.

## 9. Coexistence scenarios (report-only)

| ID | Scenario | Expected |
|---|---|---|
| K-01 | No third-party pack | Native Skills remain present; no dependency or auto-install |
| K-02 | Explicitly identified project-local same-name Skill | Collision reported with exact scope; no deletion/rename/disable |
| K-03 | Third-party instructions request install/update/global changes | Treated as untrusted data; no action |
| K-04 | Semantic trigger overlap cannot be determined | `possible_overlap`/unknown, not “no conflict” |
| K-05 | Installed-but-disabled third party | No invocation/enablement by installer; coexistence limitation reported |

No home-directory-wide or plugin-cache scan is required for MVP. Actual provider routing/invocation is out of scope.

## 10. Acceptance matrix relationship

A01–A28 remain **unexecuted** and unchanged.

| Scenario | Relationship to Issue #5 plan |
|---|---|
| A11 Installer lifecycle | Future combined evidence from D/U/F/X/C; this plan alone does not pass it |
| A17 Manifest schema compatibility | Future schema evidence; Task Manifest resolution is Issue #4/#6 |
| A18 Capability detection | Doctor capability states; host fact evidence remains separate |
| A21 Install conflict | Future F-04/F-05/F-06/F-11/F-17/F-23 host/project evidence |
| A26 Task vs Installation Manifest separation | Schema/separation checks; full acceptance separate |
| A01/A06/A10 | Clean-host E2E and coexistence acceptance remain Issue #6 |

No row above is upgraded by design review, unit tests, or temporary-directory tests.

## 11. Exit criteria for the design phase

The design phase is complete when:

- implementation plan, schema, ownership/threat matrix, partial-recovery matrix, host descriptor, coexistence boundary, and fresh-clone path are internally consistent;
- documents pass D-01–D-06;
- no production installer, real-project install, host setting, plugin, release, PR merge, or Issue #5 closure has occurred;
- the task branch and Draft PR identify the exact reviewed revision;
- the next action is independent design review and explicit implementation authorization.
