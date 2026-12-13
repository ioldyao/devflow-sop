# Product requirements — draft v0.1

> Historical v0.1 record. Superseded by the v0.2 draft at [../../specs/product-requirements.md](../../specs/product-requirements.md). Kept for design history; not a current contract.

Status: proposed for maintainer review; not implementation approval.

## Problem

AI-assisted development often scatters intent, plans, progress, test results and unpushed changes across chats and local worktrees. A new agent or machine may see code but cannot reliably determine what is being built, why, what is approved, or what remains.

## Users and outcomes

Individual maintainers and small teams using one or more coding agents across repositories and machines. They need a repeatable workflow, visible backlog and active work, independent review, recoverable engineering knowledge, and explicit authorization boundaries. Public contributors should understand the workflow without the maintainer's original context.

## Functional requirements

| ID | Requirement | Observable acceptance |
|---|---|---|
| FR-01 | Task discovery and project status | Read open tasks, PRs, owners, blockers and next actions without modifying anything; report inaccessible sources and stale evidence. |
| FR-02 | Intake and readiness | Feature, bug, refactor, debt and research/review intents; detect duplicates and dependencies; establish problem, outcome, scope and acceptance; distinguish ready, unclear, blocked and obsolete. |
| FR-03 | Versioned knowledge | Nontrivial work has approved spec/plan links resolvable at a remote commit; superseded designs explicitly identified; lightweight tasks avoid unnecessary documents. |
| FR-04 | Lifecycle | Authorized owner updates task snapshot at meaningful events, including design changes, blockers, checkpoints, review and handoff; allow regression and invalidate stale evidence. |
| FR-05 | Engineering execution | Native baseline design, planning, root-cause analysis, implementation, testing and refactoring; optional external skills can implement equivalent steps. |
| FR-06 | Review and validation | Risk-scaled independent review, actual validation output, revision-bound findings and required checks; no silent acceptance of failed or missing evidence. |
| FR-07 | Checkpoints | With scoped authorization, save coherent work, documents and safe evidence to task branch; verify remote SHA; distinguish unfinished checkpoint from final delivery; no mandatory PR for checkpoint. |
| FR-08 | Handoff and resume | Fresh agent/machine can resolve task, remote branch, design, exact revision, validation and remaining work; warn about local-only changes and missing dependencies. Ownership transfer is explicit. |
| FR-09 | GitHub project views | Board, backlog, bugs, features, blocked, review and handoff views; support milestones, parent/sub-issues and dependencies when available. One authoritative task status; no manual dual-write. |
| FR-10 | Delivery | Explicitly authorized PR, integration and release steps; bind approval/checks to revision; distinguish implemented, committed, pushed, merged and released. |
| FR-11 | Installation lifecycle | Non-invasive install/bootstrap, pinned version, doctor, upgrade and uninstall; preserve existing project rules and user edits; dry-run and conflict reporting. |
| FR-12 | Cross-host operation | Portable core, adapters and capability detection; core runs without external skill packs or old chats. Validate each claimed host and platform. |

## Nonfunctional requirements

- GitHub-first, not a replacement for GitHub. GitHub transport may be CLI, API or MCP if required operations are available.
- No mandatory Superpowers, PRP, gstack, memory plugin, proprietary coordinator, or centralized runtime.
- Project and host agnostic; no fixed languages, paths, branch names, test commands or developer identities.
- Modular contracts, minimal dependencies, documented failure handling and least privilege.
- Public-by-default documentation with secret redaction and no implicit external publication. Private security reports use an appropriate private channel.
- Risk-adaptive overhead; no mandatory elaborate PRD for a trivial fix.
- English canonical documentation proposed, Chinese entry point; user-facing interaction may use the user's language.

## State and persistence

Issues are authoritative for dynamic task status. Git stores versioned specifications, implementation plans and safe evidence; remote branches store recoverable code checkpoints. PR/CI represent integration and verification facts. Projects reflects the task state through a defined projection. Exact commit links and stable task identifiers must be machine independent.

A checkpoint is recoverable only after remote verification. Local edits, stash, unpushed commits, expired CI artifacts, credentials and external data cannot be assumed recoverable. Capture essential non-sensitive evidence durably and document separately required backups.

## Authorization

Read-only discovery by default. Allow explicit task-scoped Issue maintenance and checkpoint commit/push permissions. PR creation, merge, release, deployment and destructive operations require their respective authorization. A task record is context, not an authority to expand scope. An issue owner is a coordination declaration, not an atomic lock.

## Non-goals

No mandatory PM agent, controller, scheduler, hosted service, second progress database or replacement coding model. No automatic product decisions or automatic production deployment. No claim to recover never-persisted work. No wholesale rewrite of third-party skill packs.

## MVP success

A clean host without external skill packs can install the kit, initialize a disposable project, take a feature and a bug through risk-appropriate flows, update the board, independently review and validate, save a checkpoint, and resume it from a separate fresh clone without old session state. Test unauthorized writes, stale evidence, dependency blockers and partial GitHub failure. See [acceptance proposal](acceptance.md).
