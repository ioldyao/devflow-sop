# Issue #5 — local installation evidence

Status: **local and isolated filesystem evidence; no real user project, global host setting, plugin, GitHub lifecycle write, release, merge, or Issue #6 work.**

- Design review HEAD: `14e060cfd668d01797d60dacb388e4f54b67faed`
- Design closeout commit: `18606d85fe000c67cdf6373c15c98bb7a97040be`
- Implementation and P1–P8 safety commit: `965468a1657fa6e098b55d3c0b97d65849a6c144`
- Final P1–P8 reviewer-fix commit: `7cd748b0d91efbc4413cd019887be59bce5bf4a8`
- Independent review 1: BLOCK at `e66a26a09ae89965f0f391d0f0528fdb522a3826`; fixes at `81e3bc2d968d0a3a73240dff10f99015d47803e8` and `caa1a0f`
- Independent review 2: PASS at `1a57c5c41c40c417dc075221e56a9a9ad3f2a5d2`; subsequent residuals include hardlink verification and source cap ordering
- Independent review 3: BLOCK at `9c78dd0f77d3f46bffc846eb1518b1c83129ad10` on source-cap preflight ordering; fixed at `45a1362`
- Independent review 4: BLOCK at `82d2efafc11b24985ba6143058879ab0ada40583` on cache/credential payload allowlist; fixed at `1e39473` and `6f669a6`
- Independent review 5: BLOCK at `f13467035dda899df8a4afad80600503cc59fb88` on a crafted-journal uninstall false success; fixed at `7cd748b`
- Environment: Linux/WSL2, Python 3.13.5, Git 2.47.3, `gh` 2.46.0, Claude Code 2.1.296
- Python 3.10: **not available** on this host; no Python 3.10 execution is claimed.

## Files

| File | Contents |
|---|---|
| `unittest.log` | Historical full run: 448 tests, `OK` |
| `unittest-final.log` | Final full `python3 -m unittest discover -s tests -v` at `7cd748b`: 477 tests, `OK` |
| `e2e-summary.json` | Historical machine-readable isolated lifecycle summary |
| `e2e-commands.log` | Historical commands, cwd, exit codes, and captured output |
| `e2e-final-summary.json` | Final isolated lifecycle summary at `7cd748b` |
| `e2e-final-commands.log` | Final commands, cwd, exit codes, and captured output (large build listings truncated; key fields in the summary) |
| `host-probe.txt` | Isolated Claude Code project Skill discovery/reference-access probe |

## Deterministic lifecycle result

The harness built two fixed local distributions from the canonical source (`0.2.0-e2e-a` and `0.2.0-e2e-b`), then exercised a new temporary project:

- install dry run: no target files created;
- install apply: `confirmed_success`;
- installed launcher Doctor: `local_consistency: valid`, seven Skills present, static links valid;
- template init: `initialized: false`, template created, no `config.json`;
- upgrade preview/apply: `confirmed_success`; changed Skill replaced; obsolete owned reference removed;
- Doctor after upgrade: `local_consistency: valid`, version `0.2.0-e2e-b`;
- launcher from nested directory: resolved the project root;
- fresh clone of the vendored project: Doctor `local_consistency: valid`;
- real temporary Git repository + `git clone`: Doctor `local_consistency: valid`;
- uninstall with one user-modified Skill: `partial_success`; modified file preserved; manifest and journal retained.

Distributions used in the recorded run:

- A: `6afca1039a3ba17832fba37c41db05eb103a0e3e1192ff61c9d9aeb89cbe8557`
- B: `2b6faf5f7c710d141ed75a73467abd98a3ae1e05ca0b4b0660ded5db1f638705`

These are local fixed-build digests, not release signatures or publisher attestations.

Final exact-commit host-probe distribution: `0.2.0-i5-final3`, digest `24a49fa903ec7c998214aca6a108a786768cbb88644649863b19d793bd1c9e88`.

## Final exact-commit lifecycle (`7cd748b`)

The final harness cloned the repository locally to a new temporary directory, detached at `7cd748b0d91efbc4413cd019887be59bce5bf4a8`, and built both distributions from that clone. The second revision is a disposable commit inside the clone, not a repository change.

- A: `0.2.0-final-a`, digest `39cfbab4411b0f25a3b5fc327bdf13092f94aad9eaa6f6b7bfaa946b4e462fb8`
- B: `0.2.0-final-b`, digest `c95be42321f7269f8d0a04f82cadaeeaf8cd05878e6a389bab1dfe55e4c2a300`, source commit `a118f1d873e828bf15c78906b417e0555e480fa6`

Result: install with the expected digest pin `confirmed_success`; installed launcher Doctor `local_consistency: valid` with seven Skills and valid static links; nested-directory launcher resolved the project root; template init dry run wrote nothing (`initialized: false`); upgrade to B `confirmed_success` with `baseline_scope: independent`; Doctor `valid` at B; fresh Git clone of the vendored project `valid`; uninstall with one user-modified Skill `partial_success` preserving the file plus manifest/journal, then explicit `--resume-journal` completion `confirmed_success`; empty managed directories and `.devflow` preserved; user file unchanged; no project `__pycache__`.

The full command log and 477-test log accompany this record; `python3 -m compileall -q devflow tests` exited 0 at the same HEAD. These remain local isolated results.

## Test coverage highlights

- unowned identical bytes are not adopted;
- no-clobber create fails when a target appears after preflight;
- symlink and hard-link destinations are refused;
- malformed/duplicate/oversized JSON and path traversal are refused;
- manifest hash mismatch makes local consistency invalid;
- missing independent baseline stops upgrade/uninstall;
- journal `attempted` plus matching bytes remains `unknown`, not ownership;
- install/upgrade/uninstall failure injection preserves journal/manifest evidence;
- user config, Task Manifest, `AGENTS.md`, `CLAUDE.md`, and user Skills remain unchanged;
- dry-run and Doctor create no target files or `__pycache__`;
- distribution build rejects wrong/nonexistent HEAD, dirty-worktree payload, and source symlinks;
- install refuses a different pin instead of replacing it; same-pin reinstall is a verified no-op;
- symlinked `.devflow`/metadata and post-preflight manifest appearance are refused;
- explicit journal resume skips re-verified completed steps and blocks attempted/unknown state;
- install/upgrade/uninstall journal-only completion re-verifies the whole target before removing the journal;
- install interrupted after `distribution.json` continues only for a byte-identical target inventory;
- non-canonical, duplicate, metadata-claiming, or externally changed journals are refused without overwrite;
- source paths with unsafe components and extraction escapes are refused;
- Doctor compares manifest records with the project-local inventory and reports project-local baselines as not independent;
- partial failures retain applied, unknown, and not-attempted paths plus the metadata boundary;
- uninstall preserves all directories, including empty managed directories and `.devflow`.
- installed launcher works from project root, nested directory, and explicit other target;
- fresh-clone vendored copy verifies without the source checkout.

## Host probe

An isolated temporary project was installed, then Claude Code was invoked with only `Read` allowed, project setting sources, and strict MCP config. It reported all seven project Skills and confirmed it could read `_shared/references/tool-invocation.md`. The project remained `local_consistency: valid`, with no settings files or `__pycache__` created.

This is one observed host run. It does not prove trigger reliability, clean-host completeness, third-party coexistence, board behavior, or A01–A28 acceptance. Full host/E2E work remains Issue #6.

## Unchanged acceptance status

A01–A28 remain unchanged. A11/A17/A18/A21/A26 are not marked passed by these local results. No real GitHub lifecycle E2E, real user project installation, global host change, plugin installation, release, merge, or Issue #5 closure was performed.
