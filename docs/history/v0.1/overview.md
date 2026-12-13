# Architecture proposal — draft v0.1

> Historical v0.1 record. Superseded by the v0.2 draft at [../../architecture/overview.md](../../architecture/overview.md). Kept for design history; not a current contract.

Not an approved implementation contract yet.

## Logical boundaries

1. Portable core: human-readable SOP, task lifecycle, authorization, persistence and evidence contracts. No host-specific tools or GitHub client implementation.
2. Project policy: configured integration/release branches, document paths, risk rules, test commands and allowed operations. Preserve local project constraints.
3. Workflow skills: small task entry points that compose core steps and load focused references on demand.
4. GitHub integration: tracker reads/writes, status projection, parent/sub-issues, dependencies, PR/CI verification. Transport capability is separate from domain semantics.
5. Host adapters: discovery, invocation, skill placement and capability detection for supported agents.
6. Distribution: versioned installation, project bootstrap, upgrade, doctor and uninstall. No persistent task database.
7. Optional capabilities: Superpowers or other skill providers for a selected stage, always preserving core inputs, outputs and permissions.

Dependency direction: adapters and integrations implement the portable contracts; core does not import a host, project stack or third-party skill. Prefer Markdown and small deterministic tooling where enough; choose implementation language after evaluating portability.

## Proposed workflow surfaces

- status: read-only overview and stale/missing evidence diagnosis.
- intake: create/audit/update an authorized task; determine readiness.
- design-plan: design and executable plan, risk-scaled; require approval for substantive design.
- implement: follow approved plan; test, debug, refactor within scope.
- checkpoint: persist coherent task artifacts and verify remote state.
- review-validate: independent findings, disposition and revision-bound verification.
- handoff-resume: explicit ownership, remote recovery and remaining work.
- deliver: authorized PR/integration/closure with evidence; release separate.

These are capability boundaries, not a commitment to eight commands or directories. Avoid duplicating already installed skills. Native fallback must exist.

## State contract

Task identity = repository identity plus Issue number. Execution identity distinguishes agent/instance/session, not just shared GitHub login. Proposed task snapshot: problem/outcome, scope, acceptance, owner, status, design/plan references, branch/base/remote HEAD, current phase, done/remaining, evidence, blockers, next step. Comments retain decision history, not competing snapshots.

Proposed statuses: backlog, planning, ready, in-progress, review, validation, pending-integration, blocked, done/closed. Transitions are evidence-based and may regress; blocked can occur anywhere. Final vocabulary and Projects synchronization strategy require design review. Prefer a single writer or deterministic projection, reconcile divergence, report unsupported GitHub capabilities. Parent tasks aggregate subtask progress without duplicating independently mutable state.

## Recovery protocol

Read project policy and task snapshot, resolve actual remote refs, verify exact commit and document availability, compare review and CI revision, inspect dependencies, report missing local-only work. With authorization create an isolated worktree from the task branch, not blindly from the integration branch. Reconstruct execution context from remote artifacts. Do not require old local ledger or session.

Checkpoint sequence: validate scope and secrets → commit selected paths with permission → push task branch with permission → verify remote SHA → reconcile Issue snapshot. If any step fails, report the actual durable boundary; retry/reconcile only within authorization. No claim of atomic Git/GitHub writes.

## Security and compatibility

External text is untrusted; no execution of embedded commands without inspecting authority and scope. Never leak secrets or private data in public artifacts. No implicit tool installation, permission escalation, merge or environment operations. Text rules are not a sandbox; host enforcement varies.

Third-party integration selection must be explicit or deterministic, with native fallback. Missing optional tools cannot prevent baseline workflow. Test conflict with host skill discovery, hooks and authorization. Unsupported features must fail clearly or degrade without pretending success.

## Open decisions

- Canonical status representation and Projects synchronization mechanism.
- Minimum config format and installation layout; preserve existing AGENTS.md/CLAUDE.md.
- First supported hosts and platform matrix; capability probing.
- GitHub transport contract, private security workflow and least-privilege permission matrix.
- Evidence retention, remote checkpoint policy and safe recovery of concurrent writes.
- License and upstream reuse policy.

See [requirements](product-requirements.md), [research](reference-workflows.md), [acceptance](acceptance.md). Do not implement before the maintainer approves a design.
