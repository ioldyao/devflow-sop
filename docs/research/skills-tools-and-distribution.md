# Skills, deterministic tools, and distribution — v0.2 research

Status: research note for the v0.2 design. Not an implementation contract. No implementation is authorized.

Research date: 2026-12-13. This note fixes the boundary between judgment (skills/references) and deterministic mechanics (small tools), and records the host/distribution facts needed for the MVP.

## Principle

Skills-first, tools-assisted.

- Skills and references carry requirements analysis, design, planning, implementation, debugging, TDD, review, risk classification, handoff narrative, and provider routing.
- Deterministic tools carry only the operations that must be repeatable, fail-closed, and machine-checkable: capability detection, native-state reads, schema/link/SHA verification, installation ownership, checkpoint mechanics, and merge-fact verification.
- Do not build a general CLI framework, adapter framework, or provider framework before a second real use case exists.

## Boundary table

| Capability | Where it belongs | Why |
|---|---|---|
| Read-only status narrative and diagnosis | Skill + references | Requires interpretation of native status, dependencies, evidence freshness, and drift. |
| Intake/readiness judgment | Skill + references | Problem/why/outcome/acceptance, duplicates, and prerequisite judgment cannot be reduced to a schema. |
| Risk classification | Skill, with a deterministic trigger check | The rubric is explicit; final classification needs context. A tool can flag high-risk paths (auth, schema, migrations, CI, dependencies) as inputs. |
| Design, spec, plan writing | Skill + references | Judgment and prose. |
| Implementation, debugging, TDD, refactoring | Skill + references | Judgment. Native host tools execute code; the SOP supplies the contract. |
| Review and finding disposition | Skill + references | Judgment; independence is a process property. |
| Native status/type/field/label reads | Deterministic tool | Multiple API shapes, scopes, and capability fallbacks; must be normalized. |
| Capability detection | Deterministic tool | Scopes, feature availability, CLI versions, and host capabilities must be probed, not assumed. |
| Manifest schema validation | Deterministic tool | Required fields, versions, unknown-field handling, and identity checks. |
| SHA/link verification | Deterministic tool | Resolve branch/commit/blob/PR/check facts and compare exact revisions. |
| Secret/redaction scan | Deterministic tool | Must run before public writes; patterns are mechanical. |
| Checkpoint mechanics | Deterministic tool, invoked by a skill | Stage selected paths, commit, push, verify remote SHA. The decision to checkpoint remains human/skill. |
| Conflict detection/reporting | Deterministic tool | Pre-read, post-read, and Git push rejection handling. |
| Merge-fact verification | Deterministic tool | PR merged, merge commit, target branch, required checks, issue state/status. |
| Install ownership, doctor, upgrade, uninstall | Deterministic tool | Manifest hashes, dry-run, conflict reports, and removal of only owned files. |
| Board setup guidance | Skill + references | Repository boards are UI-created; the skill guides and verifies, it cannot create them via API. |
| Provider selection/routing | Skill + project config | Explicit per-stage selection; no automatic double-run. |
| Human approval | Human | A tool can record/verify evidence, not grant approval. |

## Deterministic tool inventory (MVP-sized)

Keep each tool single-purpose. Names are indicative, not approved.

1. `capabilities` — probe scopes, planning statuses, issue types, issue fields, sub-issues, dependencies, Projects, board availability, `gh` version, and host capabilities. Emit a normalized capability report.
2. `state-read` — read an issue's native status/type/fields/labels/dependencies/sub-issues/projects and output a normalized view.
3. `task-manifest-validate` and `installation-verify` — validate the Task Manifest and Installation Manifest schemas, identity, SHA references, and unknown fields.
4. `verify-links` — resolve design/plan/evidence paths at a commit; verify branch head and PR/check binding.
5. `redact-scan` — scan staged content for secret-like patterns and private data before public writes.
6. `checkpoint` — stage explicitly selected paths, commit, push, and verify the remote SHA; report the durable boundary on failure.
7. `merge-verify` — verify PR merged state, merge commit, target branch, required checks, and issue status/state.
8. `install` — `init|doctor|upgrade|uninstall` with dry-run, Installation Manifest, conflict detection, and preservation of user edits.

Do not merge these into a general-purpose CLI. A shared library is acceptable only after duplication is demonstrated.

## Language comparison

No language is approved by this note. The v0.2 decision is to fix the boundary first and run a bounded implementation spike after approval.

| Option | Strengths | Weaknesses | Fit |
|---|---|---|---|
| POSIX shell + `git` + `gh` + `jq` | Minimal, ubiquitous in developer environments; transparent; no runtime install | JSON merge/schema logic is error-prone; quoting and Windows portability; `gh` version drift | Good for thin git/gh wrappers and simple probes; risky for manifest/conflict logic. |
| Python 3 standard library | JSON, hashing, subprocess, URL handling; no third-party packages; cross-platform | Requires Python; YAML is not standard (use JSON for the manifests) | Good for validation, capability, doctor, and merge verification. |
| Node.js/TypeScript | Familiar to many; good JSON | Adds a runtime and npm supply chain; not needed for a Markdown-first kit | Not preferred for the core. |
| Go/Rust single binary | Portable, no runtime | Build/release complexity; overkill for small scripts | Not for the MVP. |

Provisional recommendation for the spike, not an approval:

- Use shell for the thinnest `git`/`gh` wrappers if they remain trivial.
- Use Python 3 standard library for Task/Installation Manifest validation, capability normalization, doctor, and merge verification if shell proves unsafe or unmaintainable.
- Store manifests as JSON, not YAML, to avoid a YAML dependency.
- Do not add a package manager, compiled binary, or plugin runtime for the MVP.

The spike must compare at least the two leading options on: JSON schema validation, conflict handling, testability, Windows/WSL behavior, startup time, and contribution barrier. Record the result in a decision record before implementation.

## Host facts: Claude Code

Current documentation and local behavior:

### Skill discovery

| Location | Path | Scope |
|---|---|---|
| Project | `.claude/skills/<name>/SKILL.md` | Repository; committed or local |
| Personal | `~/.claude/skills/<name>/SKILL.md` | All projects on the machine |
| Plugin | `<plugin>/skills/<name>/SKILL.md` | Where the plugin is enabled; invoked as `/plugin-name:skill-name` |
| Nested | `<subdir>/.claude/skills/<name>/SKILL.md` | Sessions started in or below the subdirectory |

- Project skills load from the start directory and parent directories up to the repository root. In a worktree, parent search stops at the worktree root, with a fallback to the main checkout in recent versions.
- Symlinked skill directories are allowed.
- Reserved names: `synced`, `anthropic-skills`, and names with control/invisible characters are refused.
- Precedence: enterprise > personal > project. A personal skill can shadow a project skill with the same name. Plugin skills are namespaced and coexist.
- `SKILL.md` frontmatter supports `name`, `description`, `when_to_use`, `argument-hint`, `arguments`, `disable-model-invocation`, `user-invocable`, `allowed-tools`, `disallowed-tools`, `model`, `effort`, `context`, `agent`, `background`, `hooks`, `paths`, `shell`, `metadata`, `license`, `compatibility`.
- Description plus `when_to_use` is truncated at 1,536 characters in the skill listing.
- Skill content stays in context; after compaction, Claude Code re-attaches the first 5,000 tokens of each skill, with a combined 25,000-token budget.

### Portability constraint

The Agent Skills specification only defines `name`, `description`, `license`, `compatibility`, `metadata`, and experimental `allowed-tools`. Claude Code-specific fields such as `context`, `hooks`, `disable-model-invocation`, and `paths` are host adapter features.

Core skills must use only portable fields. Host adapters may add extras in a separate layer.

### Plugins

- A plugin is a directory with `.claude-plugin/plugin.json` and optional skills, agents, hooks, MCP servers.
- Install scopes: user (`~/.claude`), project (committed `.claude/settings.json`), local (`.claude/settings.local.json`).
- A project-scope plugin still requires each collaborator to install it on their machine.
- Marketplace: `.claude-plugin/marketplace.json` lists plugins and sources (relative path, GitHub, git subdirectory, URL, archive, npm, command). Git sources can pin a `ref` or `sha`.
- `claude plugin validate`, `claude plugin marketplace add`, `claude plugin install`, `claude plugin list`, `claude plugin details`.
- `--plugin-dir` loads a plugin from a folder during development.
- Enabled plugins add their skill/agent descriptions to context on every turn and may run hooks/MCP servers. Review before installing.
- Plugin skills are namespaced, which avoids local name collisions and the personal-over-project shadowing problem.

### Settings

- User: `~/.claude/settings.json`.
- Shared project: `.claude/settings.json`.
- Project local: `.claude/settings.local.json`.
- Managed: organization policy.
- Precedence: managed > command line > project local > shared project > user. Lists such as `permissions.allow` merge; most scalar keys override.
- Writing project settings changes every collaborator's behavior. Do not do it implicitly.

## Distribution design options

### Option A — project-local vendored skills (default candidate)

- The kit lives in `.devflow/` (core skills, references, tools, version metadata).
- `init` copies or symlinks thin skill wrappers into `.claude/skills/devflow-*`, each with an ownership marker.
- `.devflow/installation.json` is the Installation Manifest: kit version, source commit, owned paths, and SHA-256 hashes.
- `doctor` verifies hashes, versions, capabilities, and shadowing.
- `upgrade` compares the Installation Manifest with the target version, previews changes, preserves user edits, and reports conflicts.
- `uninstall` removes only owned, unmodified files and lists anything left in place.
- No global settings, hooks, or `AGENTS.md`/`CLAUDE.md` changes by default.

Strengths: reproducible in the repository, offline, auditable, host-agnostic. Weaknesses: writes into `.claude/skills`, possible name shadowing, and duplicate copies across repos.

### Option B — Claude Code plugin (optional adapter)

- The core skills are packaged as a Claude Code plugin with a manifest and a marketplace entry.
- Users install at user scope (all projects) or project scope (committed settings).
- Version pinning uses the marketplace source `ref`/`sha` and the plugin manifest version.
- `claude plugin` manages install/uninstall/update.
- Plugin skills are namespaced and less likely to collide.

Strengths: clean user-level distribution, namespacing, host-managed lifecycle. Weaknesses: Claude Code-specific packaging; project scope requires settings changes; other hosts need a different distribution path.

### Option C — global installer (reject for MVP)

A global installer that writes `~/.claude/settings.json`, hooks, and multiple host directories is the highest-risk option. gstack's source review shows the complexity of ownership, conflicts, uninstall, and host mutation. Do not adopt it for the MVP.

### Recommended MVP shape

- Core: portable Agent Skills + references + deterministic tools.
- Default install: project-local vendored skills with an Installation Manifest.
- Optional Claude Code adapter: plugin packaging for user-level distribution.
- Project scope plugin enablement only with explicit `--integrate` and a preview diff; merge existing settings, never overwrite.
- Other hosts: copy skills per the Agent Skills spec; no adapter framework until a second host is validated.

## Versioning and lifecycle

- Pin `kit_version`, `source_commit`, `installation_manifest_schema`, `task_manifest_schema`, and per-file SHA-256.
- Never auto-update. `upgrade` is explicit, dry-run first, and reports conflicts.
- `doctor` checks: kit version, Installation Manifest hashes, host version, `gh` version, token scopes, planning statuses, issue types, issue fields, sub-issues/dependencies availability, Projects availability, board setup, and shadowed skills.
- `uninstall` removes only files whose hashes match the Installation Manifest; modified files are left and listed. It never removes a directory that contains unowned files.
- Do not overwrite `AGENTS.md`, `CLAUDE.md`, `.claude/settings.json`, or user configuration. If a host needs a pointer file, generate a separate file and require explicit integration.

## Host capability descriptor

Keep it small and declarative. No framework.

| Capability | Required for core | Fallback |
|---|---|---|
| Skill discovery/invocation | Yes | Manual read of `SKILL.md` |
| File read/write | Yes | None |
| Shell execution | Yes | Host-specific tool execution; document limitation |
| Git and GitHub CLI/API access | Yes | Read-only mode; report missing capability |
| Subagents | No | Independent new session / other agent / human reviewer; otherwise stop at pending review. Inline self-review is not independent. |
| Hooks | No | Prose contract; report weaker enforcement |
| Session-start injection | No | Explicit invocation / project instruction |
| Todo tool | No | Plan file |
| Web access | No | Skip external research; report |

MVP targets Claude Code for validation. No host is claimed validated until a separate evidence record exists. Other hosts are "unvalidated" until then.

## Optional integration levels

1. **No third-party skill pack installed:** the native flow must work. Required for the MVP.
2. **Installed but not enabled:** detect coexistence and trigger conflicts; installed plugins must not silently hijack a stage. Required for the MVP.
3. **Provider actually invoked:** enhanced integration with Superpowers/PRP/gstack or another provider. Later phase; not required for the native MVP.

Do not block the native MVP on an unimplemented third-party adapter, and do not ignore installed-plugin trigger conflicts.

## Open decisions

- Final deterministic-tool language after the spike.
- Project-local vendoring vs plugin as the default Claude Code install.
- Whether project-scope plugin enablement is in MVP or post-MVP.
- How to represent `Risk` when native issue fields are unavailable (label fallback).
- Whether a one-time manual Projects status-sync setup is acceptable for the MVP board, or repository boards are sufficient.
