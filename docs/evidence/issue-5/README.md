# Issue #5 — local installation evidence

Status: **local and isolated filesystem evidence; no real user project, global host setting, plugin, GitHub lifecycle write, release, merge, or Issue #6 work.**

- Design review HEAD: `14e060cfd668d01797d60dacb388e4f54b67faed`
- Design closeout commit: `18606d85fe000c67cdf6373c15c98bb7a97040be`
- Implementation commit: `afdbbae74f970a7bc6a964bde6aacba1fc89552c`
- Environment: Linux/WSL2, Python 3.13.5, Git 2.47.3, `gh` 2.46.0, Claude Code 2.1.296
- Python 3.10: **not available** on this host; no Python 3.10 execution is claimed.

## Files

| File | Contents |
|---|---|
| `unittest.log` | Full `python3 -m unittest discover -s tests -v` run: 432 tests, `OK` |
| `e2e-summary.json` | Machine-readable isolated lifecycle summary |
| `e2e-commands.log` | Commands, cwd, exit codes, and captured output for the isolated lifecycle |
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

- A: `f483f3f6b2456ad546640221850282fffc2defec08751b176ce363d8ab0f337a`
- B: `205bf1aa374968a1e0c19dd4f70f8788b61de702c3fd1a2daeffec78cda8eeac`

These are local fixed-build digests, not release signatures or publisher attestations.

Final exact-commit host-probe distribution: `0.2.0-i5-final`, digest `e12f8da497284757eafb5398a37324de8429b9884b4e9e96d98f90214e812aa9`.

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
- installed launcher works from project root, nested directory, and explicit other target;
- fresh-clone vendored copy verifies without the source checkout.

## Host probe

An isolated temporary project was installed, then Claude Code was invoked with only `Read` allowed, project setting sources, and strict MCP config. It reported all seven project Skills and confirmed it could read `_shared/references/tool-invocation.md`. The project remained `local_consistency: valid`, with no settings files or `__pycache__` created.

This is one observed host run. It does not prove trigger reliability, clean-host completeness, third-party coexistence, board behavior, or A01–A28 acceptance. Full host/E2E work remains Issue #6.

## Unchanged acceptance status

A01–A28 remain unchanged. A11/A17/A18/A21/A26 are not marked passed by these local results. No real GitHub lifecycle E2E, real user project installation, global host change, plugin installation, release, merge, or Issue #5 closure was performed.
