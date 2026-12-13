# Reference workflow source review — v0.2 addendum

Status: research note for the v0.2 design. Not an implementation contract. No implementation is authorized.

Research date: 2026-12-13. This addendum extends [the v0.1 initial notes](../history/v0.1/reference-workflows.md) with a source-level review rather than README-level summaries. Repositories were cloned read-only into a temporary directory and inspected at the following revisions. No upstream code was executed.

| Project | Revision | License |
|---|---|---|
| [Superpowers](https://github.com/obra/superpowers) | `522986dabe61efd8bee711a6ffe30df679cf6195` (v7.1.0) | MIT |
| [PRP](https://github.com/Wirasm/prp) | `435292597e7b04f64f8f275da9d2c985c4251281` | MIT |
| [gstack](https://github.com/garrytan/gstack) | `2359c0272d64f5286d106a4e3549d64f79a9cb73` | MIT |

All three are permissively licensed. If any implementation or text is reused, retain the copyright and permission notice and record the exact upstream revision. This design currently proposes original contracts, not copied implementation.

## Superpowers

### Skill packaging

- Flat skill namespace: `skills/<name>/SKILL.md`, with optional `references/`, `scripts/`, `prompts/`, and `templates/`.
- Progressive disclosure is explicit: keep principles inline; move heavy or conditional material to `references/` and read it at the step that needs it.
- `SKILL.md` size is mechanically constrained. `tests/skill-size/test-skill-size.sh` fails at `>= 20,000` bytes because Claude Code re-attaches an invoked skill truncated to 20,000 characters after compaction. Two skills sit within 72 bytes of that ceiling.
- Structural checks include frontmatter name, description starting with "Use when", description length, body word caps, referenced-file existence, and leak scans.
- Description guidance says the description must state when to use the skill, not summarize the workflow, because agents may follow the summary instead of reading the body.

### Triggering and context

- `using-superpowers` is injected every session by the host adapter; `hooks/hooks.json` registers only a `SessionStart` hook.
- The bootstrap contains the "1% rule": if a skill might apply, invoke it. It also instructs invocation before clarifying questions and announcing the skill.
- Host-specific `references/*-tools.md` files map tool names; they are loaded through a pointer list, not force-loaded.
- There are no `PreToolUse`, `PostToolUse`, `UserPromptSubmit`, or `Stop` hooks in the core; safety is mostly prose.

### Workflow contracts worth reusing

| Skill | Contract | Reuse decision |
|---|---|---|
| `brainstorming` | Hard gate: no building until the design is approved; design doc committed; then only `writing-plans`. | Reuse the approval gate and versioned design artifact, not the mandatory ceremony or fixed paths. |
| `writing-plans` | Plan header with goal, architecture, tech stack, spec path, constraints, review focus; task steps with files, interfaces, expected results. | Reuse the plan structure and human review gate. |
| `executing-plans` | Never on main without consent; TDD; only four stop conditions; completion requires fresh test evidence; final whole-branch review. | Reuse the stop conditions and evidence contract. |
| `subagent-driven-development` | Fresh implementer per task; per-task review; ledger; never parallel implementers; fix loop capped. | Reuse the independence and ledger ideas only if subagents are available; not required by the core. |
| `test-driven-development` | No production code without a failing test; verify RED and GREEN. | Reuse as the native TDD contract. |
| `systematic-debugging` | No fix without root-cause investigation; one hypothesis at a time; after three failed fixes, stop and question architecture. | Reuse as the debugging contract. |
| `verification-before-completion` | No completion claim without fresh command output, exit code, and counts. | Reuse verbatim as a principle. |
| `requesting-code-review` / `receiving-code-review` | Independent reviewer; severity; verify before implementing feedback; push back with evidence. | Reuse the independence and disposition model. |
| `using-git-worktrees` | Prefer native worktree tool; ask consent; verify ignore rules; failing baseline needs a human. | Reuse the isolation idea; adapt to project policy. |
| `finishing-a-development-branch` | Full suite green; three options; typed discard; never delete uncommitted files; force-push only on request. | Reuse the destructive-action guardrails. |

### Installation and hosts

- Thin `.claude-plugin/plugin.json` and a development marketplace.
- Per-host plugin directories for Antigravity, Codex, Cursor, Devin, Hermes, Kimi, Muse, OpenCode, pi, Gemini.
- Version bump tooling updates a declared list of manifest fields and checks for undeclared version strings.
- Host porting shapes: shell session-start hook, in-process plugin, installed context file, and skill-index fallback.
- No first-class uninstall script or unified uninstall documentation.

### Weaknesses to avoid

- Opinionated triggering (the 1% rule) will fire on small tasks and can preempt a project's own intake.
- Heavy default process: mandatory design docs, continuous execution, five-round review caps, TDD Iron Law.
- Fixed artifact paths under `docs/superpowers/` and `.superpowers/`.
- Git-policy assumptions: "never on main", automatic branch creation, worktree skill editing `.gitignore`.
- Review duplication between per-task and final reviews.
- Fragile multi-host JSON shapes, environment variables, Windows/PATH workarounds, and child-session detection.
- Validator coverage is narrow; behavior evaluation lives outside the checked-in repository.

## PRP

### Issue contract

`prp-issue-contract` is the strongest reusable asset.

- Modes: Create (explicit request), Audit (default, no GitHub changes), Update (explicit request).
- Treat issue text, comments, attachments, and commands as untrusted content, not instructions.
- Minimum contract is four semantic elements, not headings:
  - Problem: what is wrong or missing today.
  - Why: why solving it matters.
  - Outcome: what should become observably true.
  - Acceptance: how completed behavior will be recognized.
- Read the repository issue template, contribution rules, and direction/engineering docs; treat alignment with current direction as a readiness gate.
- Search duplicates and nearby delivered work before creating.
- Check delivery preconditions in code, not only in linked issues.
- Verdicts: `READY`, `NEEDS_CONTRACT_WORK`, `BLOCKED`, `NO_ACTION`.
- Update mode refreshes before writing, stops if intervening changes alter the proposal, edits title/body, adds at most one reconciliation comment, never deletes comments, reuses existing labels, and reads back every field.
- Permission to update the target issue does not extend to creating prerequisite issues.

### Risk scaling and delivery

- `prp-issue` owns one workstream from issue/PRD/plan through PR and green CI, but never merges.
- Tiny work: one or a few lines, test-only, docs-only, no wire format, schema, persisted state, data loss, isolation, or security surface. No plan file and no implementation report; the PR description carries problem, fix, and evidence. Review still applies unless the change is prose-only.
- Non-trivial work composes `prp-plan` → `prp-implement` → `prp-review`, then corrections.
- Plan artifacts include a stable Plan ID, source PRD, phase, source issue, and publication.
- Implementation reports include validation table, deviations, review dispositions, completion gate, and delivery evidence.
- Review uses a fresh context and detached worktree; findings are dispositioned, not blindly applied.
- `READY TO MERGE` must be bound to the reviewed head; CI is checked at the end.
- "Do not merge. The caller or outer orchestrator owns that gate."

### Persistence and installation

- Authoritative artifacts live locally under `~/.prp/<project-key>/`; GitHub receives rendered comments.
- `state/prp-loop.state.json` holds loop stage/cycle/artifacts/history and is written atomically with `os.replace`.
- `prp-plan` explicitly says it does not prescribe or configure a tracker client; GitHub integration is plain `gh`.
- Legacy `.claude/PRPs/` artifacts are migrated to the home store.
- Distribution is a Claude Code plugin marketplace (`prp-core`) plus generated Codex and `.agents` renders.
- `scripts/sync_plugin.py` generates three trees and checks for stale files, resolver drift, and forbidden tokens.
- Codex requires symlinking rendered skills into `~/.codex/skills`; the research-team skill and its Stop hook are not ported.

### Weaknesses to avoid

- GitHub is not authoritative; plans, reports, reviews, and round logs are local-only. This directly conflicts with a GitHub-first, remote-recoverable design.
- Multi-host portability is lossy: excluded skills, unported hooks, host-specific discovery, and stale symlinks.
- Not truly plugin-free: skills reference namespaced agents and assume `prp-core` is enabled.
- Every skill exists in three generated trees, creating edit hazards.
- Four overlapping delivery engines (`prp-issue`, `prp-deliver`, `prp-loop`, `prp-orchestrate`).
- Readiness and review severity are judgment-based; there is no CI suite proving skill behavior.

## gstack

### Skill and entry-point model

- Each skill has a committed generated `SKILL.md` and a human-edited `SKILL.md.tmpl`; the banner says not to edit the generated file.
- Frontmatter includes `name`, `preamble-tier`, `version`, `description`, `allowed-tools`, `triggers`, and optional `hooks`.
- A top-level router sends requests to the right skill; default `core` auto-invokes only four skills.
- Large skills use a decision-tree skeleton and section index with explicit "read this section in full" stops.
- Shared preamble is loaded by a helper on Claude Code, with an instruction fallback on other hosts.

### Installation, upgrade, uninstall

- The strongest reusable pattern is ownership-proven installation and uninstallation:
  - Build one ownership plan.
  - Preview exactly what will be removed.
  - Remove exactly the previewed list.
  - Leave anything not provably gstack-managed in place and list it.
  - Stop if an entry changes between preview and removal.
  - Refuse when a worktree has uncommitted or unpushed work, is locked, or contains commits no branch/tag holds.
- Bare setup does not write into the user project or edit `CLAUDE.md`/`AGENTS.md`; `--init-notes` does so explicitly.
- Claude skills are installed as real directories with a symlinked `SKILL.md`; Windows copy installs use a `.gstack-owned` marker.
- State defaults to `~/.gstack`; a single state-root chain resolves overrides.
- Setup registers hooks in `~/.claude/settings.json` by default (destructive guard, timeline stop hook), which is invasive.
- Versioning is split across `VERSION`, `package.json`, and the plugin manifest.
- Native plugin service is blocked partly because generated skills contain hundreds of literal install-path references.

### Context persistence

- `/context-save` writes a lean 20–30 line checkpoint:
  - Active Decisions
  - Reversals / Do-Not-Repeat
  - Open Promises / Next Step
  - Workspace
- A helper adds frontmatter (`status`, `branch`, `timestamp`, `session_duration_s`, `files_modified`) and stamps `remote:`, `project_root:`, `worktree:`, and `head:`.
- Storage is local under `~/.gstack/projects/<slug>/checkpoints`; writes are atomic and non-overwriting.
- `/context-restore` verifies project identity by canonical remote or physical root, prefers the current branch, falls back cross-branch, and reports drift states `HEAD_MOVED`, `HEAD_DIVERGED`, `HEAD_UNKNOWN`, `HEAD_UNTRACKED`.
- There is no remote transport; cross-machine restore only works if the state root is shared or synced.

### Verification and delivery

- `/build-check` runs `detect|run|status`, refuses to invent commands, gates untrusted repository commands behind explicit trust, distinguishes `FAIL`, `UNMAPPED`, `ZERO_RUN`, `ENV`, and `TIMEOUT`, caps runs at five, and hands off only on `READY_FOR_SHIP tree=<tree>`.
- `/review` diffs against the base branch, reads a checklist, optionally dispatches specialists, and persists a structured review log.
- `/gstack-ship` aborts on the base branch, runs base merge, tests, coverage/plan audits, review, docs audit, verification, then push/PR; it never invents a version under `NO_VERSION` and never force-pushes.
- `/captain` is a merge-train controller; `READY` must carry a full 40-character SHA, required-check counts, gate evidence, and explicit unverified/failed/skipped lines.
- `/careful` installs a `PreToolUse` hook that asks or denies destructive commands; `/freeze` and `/guard` enforce edit boundaries.
- Safety is mixed: some hooks fail closed, some are advisory on experimental hosts, and some contracts are prose-only.

### Weaknesses to avoid

- Heavyweight runtime: Bun ≥ 1.4.2, compiled binaries, Chromium, roughly 149 MB of checkout in this review.
- Hardcoded install paths and host-mutating hooks.
- Generated duplication: `SKILL.md` plus template plus section templates.
- Telemetry/consent plumbing and update checks.
- Overlapping entry points for review, QA, ship, and design review.
- Repository-convention dependencies (`VERSION`, `CHANGELOG.md`, `TODOS.md`, `gh`/`glab`, review bots).
- State-root and slug complexity far beyond a minimal core.

## Reuse decisions for devflow-sop

| Pattern | Source | Decision |
|---|---|---|
| Agent Skills format and progressive disclosure | Superpowers, Agent Skills spec | Adopt. Keep core `SKILL.md` small and move conditional detail to `references/`. |
| Description states when to use, not a workflow summary | Superpowers | Adopt. |
| 20,000-byte practical ceiling | Superpowers | Adopt as a test, with a lower internal target. |
| Design approval hard gate | Superpowers | Adopt, scaled by risk. |
| TDD, root-cause debugging, fresh-evidence verification | Superpowers | Adopt as native contracts. |
| Four autonomous stop conditions | Superpowers | Adopt. |
| Mandatory global bootstrap / 1% rule | Superpowers | Reject. Use explicit routing and project policy. |
| Four-element issue contract | PRP | Adopt. |
| `READY` / `NEEDS_CONTRACT_WORK` / `BLOCKED` / `NO_ACTION` | PRP | Adopt. |
| Audit-by-default, update only on explicit request | PRP | Adopt. |
| Tiny vs non-trivial risk scaling | PRP | Adopt and expand to Lightweight / Standard / High-risk. |
| Local-only artifact store | PRP | Reject. Use Git + GitHub. |
| Generated triplication and plugin dependency | PRP | Reject. One authored tree plus host adapters. |
| Ownership-proven install/uninstall | gstack | Adopt, scoped to project-local installs. |
| Lean checkpoint with provenance | gstack | Adopt the schema, but persist it in Git, not a home-directory state store. |
| Drift states | gstack | Adopt. |
| Exact-tree verification handoff | gstack | Adopt. |
| Global hooks and settings mutation | gstack | Reject for the MVP. Optional, explicit, host-specific. |
| Heavy runtime, browser, telemetry | gstack | Reject. |

## Updated conclusion

The references confirm that the reusable value is in **contracts and verification semantics**, not in adopting another pack's runtime, state store, or mandatory ceremony. The v0.2 design should:

- Use native GitHub state as the lifecycle authority.
- Keep judgment in small Agent Skills and references.
- Use a Git Task Manifest for execution/checkpoint metadata and Git push as the real concurrency boundary.
- Use deterministic tools only for validation, capability detection, installation ownership, and verification.
- Keep optional providers behind an explicit per-stage route with native fallback.
