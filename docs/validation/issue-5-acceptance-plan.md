# Issue #5 — acceptance plan (proposal)

Status: **Design closeout approved 2026-12-14; local implementation executed.** Deterministic unit, isolated filesystem, failure-injection, fresh-clone, and one isolated Claude Code discovery/reference probe passed. Real-user projects, global host settings, plugins, real GitHub lifecycle writes, clean-host E2E, and A01–A28 acceptance remain out of scope and unchanged.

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

## 3. Design-closeout checks (I1–I9)

| ID | Check | Pass condition |
|---|---|---|
| D-01 | Document links | Every relative Markdown link resolves |
| D-02 | A-status preservation | A01–A28 table remains unchanged |
| D-03 | Scope | Design closeout is separate from implementation commit; changes stay in authorized files |
| D-04 | Secret/path scan | No tokens, credentials, machine-specific paths, or caches added |
| D-05 | Task/Installation/config separation | No duplicated task state or project config ownership |
| D-06 | No unsupported claims | Host/installer/A-scenario claims match actual evidence |
| D-07 | I1 invocation | Source and installed launcher forms share one Skills contract; subprocess verified |
| D-08 | I2 distribution | Deterministic inventory/build/bootstrap pin, no circular digest or release dependency |
| D-09 | I3 independent baseline | Prior inventory explicitly supplied or upgrade/uninstall stop |
| D-10 | I4 journal attribution | Plan/hash alone cannot establish operation ownership |
| D-11 | I5 filesystem semantics | No-clobber create survives post-preflight race; replacement residual race disclosed |
| D-12 | I6 init | Template vs configured mode, existing validator and observed facts used |
| D-13 | I7 Doctor | Local no-write; explicit online read-only reuses existing capabilities |
| D-14 | I8 host validation | Isolated checks or exact limitation recorded; Issue #6 boundary preserved |
| D-15 | I9 legal/cache | License/notice/metadata distributed; no pycache/cache cleanup side effects |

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
| U-16 | Distribution inventory | `devflow.distribution/v1` deterministic bytes; version/source pin; required roles/files; no self-hash |
| U-17 | Distribution build/verify | Canonical source to `dist/`; exact payload only; byte-identical rebuild; verify catches missing/extra/hash/role/path errors |
| U-18 | License/notice/metadata | MIT LICENSE, notices, `METADATA.json` present, inventoried, hash-verified, and uninstallable |
| U-19 | Baseline scope | Local consistency and independent baseline reported separately; missing prior baseline stops upgrade/uninstall |
| U-20 | Journal attribution | `planned`/`attempted`/`created_confirmed`/`unknown` distinct; plan+hash never equals ownership |
| U-21 | No-clobber semantics | Create uses link/O_EXCL; target appearing after preflight is not overwritten; replace only verified owned path |
| U-22 | Invocation contract | Installed launcher commands and source `python3 -m devflow` documented once; no second Skills tree |
| U-23 | Python cache safety | Launcher/read-only operations do not create target `__pycache__`; no cache ownership or recursive deletion |
| U-24 | Init modes | Template reports incomplete; configured validation reuses existing schema; no guessed identity/branch/authority |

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
| F-29 | Distribution build from source | Fixed version/source commit produces installable `dist/`; verify passes; no release artifact required |
| F-30 | Install from built distribution | Actual launcher runs after install from a different cwd and from a subdirectory |
| F-31 | Template init | Incomplete template written; `initialized: false`; no config.json created |
| F-32 | Configured init | Real read-only repository facts produce config accepted by existing `validate_config`; no GitHub mutation |
| F-33 | Doctor local vs online | Local mode performs no network/write; online mode reuses read-only identity/capability and reports scope |
| F-34 | Prior baseline required | Upgrade/uninstall without `--prior-source`/`--prior-inventory` stop; project-local baseline is labeled, not independent |
| F-35 | Obsolete owned file | Upgrade deletion only after verified prior hash/inventory and explicit preview; modified obsolete file preserved |
| F-36 | License/notice preservation | Installed LICENSE/notices/metadata verify; uninstall removes only verified owned copies |
| F-37 | No target pycache | Dry-run, Doctor, install/upgrade/uninstall do not create target `__pycache__` |
| F-38 | Fixed-version second distribution | Upgrade to a second built version; both pins are explicit and old/new files reconcile |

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
| X-13 | Interrupted between create and journal completion | `attempted` + matching bytes remains `unknown`; preserved, not adopted/deleted |
| X-14 | Journal says `created_confirmed` but bytes/pin differ | Conflict/unknown; preserve; no resume or cleanup claim |
| X-15 | Obsolete-file deletion interrupted | Remaining manifest/baseline evidence retained; only verified removals reported; retry requires explicit preview |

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
| C-09 | Old source checkout removed | Reinstall works from committed vendored copy or explicit fixed distribution/pin; no old absolute path |
| C-10 | Two fixed versions | Build/retain two source-pinned fixture distributions; upgrade and rollback reporting never infer moving latest |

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
| H-09 | Installed tool invocation | Seven installed Skills reference the launcher contract; a representative command runs from the installed project |
| H-10 | Isolated discovery limits | If an isolated host cannot be used, record the exact restriction and do not claim discovery/trigger compatibility |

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
- at design closeout, no production installer, real-project install, host setting, plugin, release, PR merge, or Issue #5 closure had occurred; implementation is recorded separately in §12;
- the task branch and Draft PR identify the exact reviewed revision;
- the next action is independent design review and explicit implementation authorization.

## 12. Local execution record (2026-12-14)

Implementing commit evidence is recorded under [`../evidence/issue-5/`](../evidence/issue-5/README.md).

| Layer | Result |
|---|---|
| Compileall + full unittest | 477 tests, `OK`, Python 3.13.5 |
| Distribution build/verify | Two fixed local distributions; hash/path/role verification passed |
| Install dry-run/apply | Dry-run created nothing; apply `confirmed_success`; 69 files verified |
| Launcher | Installed launcher ran from root, nested directory, explicit other target; no `PYTHONPATH` |
| Doctor local | `local_consistency: valid`; seven Skills; links valid; no pycache |
| Doctor baseline | Explicit independent distribution baseline reported `verified`; the project-local inventory is reported as `baseline_scope: project_local` / `independent_baseline: unverified` |
| Doctor online | Explicit read-only identity/auth/capability/authority report; no GitHub writes |
| Init | Template `initialized: false`; configured init produced config accepted by existing validator |
| Upgrade | Two fixed versions; replace/delete/verification passed |
| Uninstall | Modified file preserved; manifest/journal retained; partial result honest |
| Failure injection | Install/upgrade/uninstall partial or unknown with retained evidence |
| Fresh clone | Vendored copy valid without source checkout |
| Claude Code host probe | Seven project Skills discovered; shared reference readable; project unchanged |

Not executed: Python 3.10 (not installed), full clean-host feature/bug/recovery flow, real GitHub lifecycle E2E, actual third-party plugin coexistence, board activation/observation, and A01–A28 acceptance. No compatibility claim is made beyond the recorded one-project host probe.

A01–A28 statuses remain unchanged.

## 13. P1–P8 safety regressions

| ID | Check | Expected |
|---|---|---|
| P-01 | Nonexistent source commit | Build refuses; no distribution |
| P-02 | `HEAD` differs from requested commit | Build refuses; no distribution |
| P-03 | Dirty/untracked payload edit | Built bytes equal committed tree bytes; dirty edit absent |
| P-04 | Source symlink/gitlink/special file | Build refuses before payload copy |
| P-05 | Install over different pin | Refused as upgrade-required; installed manifest unchanged |
| P-06 | Same-pin complete reinstall | Verified no-op; no writes |
| P-07 | Malicious existing manifest | Refused; user file bytes unchanged |
| P-08 | Symlinked `.devflow` / metadata | Refused before target write; outside directory unchanged |
| P-09 | Manifest appears after preflight | No-clobber refusal; user file unchanged |
| P-10 | Expected distribution digest mismatch | Verify/install/upgrade stop |
| P-11 | Resume install/upgrade/uninstall after confirmed step | Completed paths skipped, pending safe steps continue, journal cleared only after full verification |
| P-12 | Resume with attempted/unknown entry | Blocked; evidence preserved |
| P-13 | Partial failure after several operations | Report retains applied, unknown, and not-attempted paths |
| P-14 | Uninstall with unlisted directory | Unlisted directory and user files remain |
| P-15 | Journal-only completion for install | All payload/manifest state re-verified; journal cleared; no rewrite |
| P-16 | Install interrupted after `distribution.json` | Safe continuation only for a byte-identical target inventory; journal/pin/pre-state checks pass |
| P-17 | Journal claims metadata or duplicates a path | `INSTALL_JOURNAL_INVALID`; no payload or manifest write |
| P-18 | Journal changed between planned and completion writes | Operation stops; changed journal bytes are not overwritten |
| P-19 | Source path with unsafe component | Build refuses before payload extraction |
| P-20 | Prior manifest records disagree with prior inventory | Upgrade/uninstall refuse; forged ownership is not adopted |
| P-21 | Unsupported prior-inventory schema / missing installed file | Typed `INSTALL_SCHEMA_UNSUPPORTED` / `INSTALL_FILE_MISSING` error, no `NameError` |
| P-22 | `uninstall --resume-journal` without `--apply` | Dry-run only; journal remains |
| P-23 | Plain apply with a completed journal still present | Refuses; journal-only cleanup requires `--resume-journal --apply` |
| P-24 | `--dry-run` combined with `--apply` / `--authorize-config` | Refused; dry-run remains the default |
| P-25 | Hardlinked payload file | Doctor reports invalid; uninstall preserves it |
| P-26 | Source payload over file/size caps | Build refuses before reading blob contents |
| P-27 | Cache/credential-like or non-text source payload | `.pem`/`.bin`/`__pycache__`/binary/non-UTF-8/known token patterns are refused; only `.py` tools and `.md` Skills/references are accepted |
| P-28 | Non-`.md` file under an installed Skill | Distribution/installation path policy refuses it |
| P-29 | Hidden/cache path or known token/private-key marker | Build refuses before publication; scanner is not exhaustive secret detection |
| P-30 | Journal completion status mismatches its action | `INSTALL_JOURNAL_INVALID`; manifest/distribution evidence retained |
| P-31 | Uninstall completion with any manifest payload still present | No `confirmed_success`; metadata is not removed first |

These are local deterministic checks; they do not change A01–A28.
