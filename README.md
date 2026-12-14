# devflow-sop

An independent, GitHub-first software engineering workflow kit for AI coding agents.

**Status: v0.2 overall design approved (2026-12-13). Issue #2 Slice A read-only and Slice B authorized lifecycle are implemented and merged to `main`; D10 real-platform main paths were executed in disposable private repositories. Issue #3 native Skill contracts and implementation are complete and locally verified; final integration status is recorded in Issue #3 and PR #9. Issue #4 checkpoint/handoff/recovery is merged. Issue #5 project-local installation is implemented and locally verified; Claude Code host E2E, release distribution, full A01–A28 acceptance, and the remaining phases are not complete. Issue #2 integration is recorded at merge `f29adf5`; Issue #3 is tracked in its Issue.**

[简体中文](README.zh-CN.md) · [Product requirements](docs/specs/product-requirements.md) · [Architecture](docs/architecture/overview.md) · [Acceptance](docs/validation/acceptance.md) · [Roadmap](docs/roadmap.md) · [Decisions](docs/decisions/v0.2-decision-proposals.md) · [Research](docs/research/github-native-capabilities.md) · [Issues](https://github.com/ioldyao/devflow-sop/issues)

## Why

A coding session should be disposable. A project should not be. Discover current work, understand approved designs, review evidence, and resume a remotely saved task on another machine without recovering an old chat or copying an entire workspace.

## Intended workflow

Intake → design → plan → implement → review → validate → integrate. Tasks may pause, resume, regress, or be handed off. Small fixes use a lightweight path; high-risk changes require an explicit design and evidence plan.

GitHub Issues hold native lifecycle state; Git holds versioned specifications, plans, recoverable checkpoints, and recovery metadata; PRs and CI hold integration and verification facts. Repository boards and optional Projects provide board views, not competing state stores.

## Independence

The core must operate without Superpowers, PRP, gstack, memory plugins, or a persistent coordinator. Optional integrations can enhance individual steps without changing the output contract. Host adapters and project policy are separate from the portable core. Support claims require actual tests.

## Getting started

Project-local installation is implemented and locally verified; there is no release artifact or verified Claude Code host compatibility yet. Build a fixed distribution from this source, preview/install it into a project, initialize policy separately, and run Doctor. See [Project-local installation](docs/installation.md).

```bash
python3 -m devflow distribution build --root . --output /tmp/devflow-dist --version 0.2.0 --source-commit <full-commit>
python3 -m devflow install --project-root /path/to/project --source /tmp/devflow-dist --version 0.2.0 --source-commit <full-commit>
python3 /path/to/project/.devflow/bin/devflow.py doctor
```

Installation does not create `.devflow/config.json`; use explicit `init --template` or configured `init`. It does not modify global host settings, plugins, or Git history. The build requires `--source-commit` to equal the checked-out Git `HEAD` and reads that commit tree, not uncommitted working-tree changes. Python 3.10+ is required; this environment executed the suite on Python 3.13.5, and Python 3.10 execution is not claimed.

Issue #2 provides:

- **Slice A:** read-only config/identity/capabilities/status/audit and the `devflow-status` / `devflow-task` audit Skills.
- **Slice B:** explicitly authorized issue create/update, native and Compatible lifecycle, type, labels, risk, dependencies, sub-issues, snapshot maintenance, pre/post verification, conflict controls, and four write outcomes.
- **D10:** real-platform validation of the main native-status, Compatible-label, type, label, dependency/sub-issue, snapshot, and refusal paths in two disposable private repositories. Results are in [`docs/evidence/d10-20261213t143804z/matrix.md`](docs/evidence/d10-20261213t143804z/matrix.md).

Issue #3 native engineering Skills (implemented and locally tested; real-host/GitHub E2E not executed):

- Existing read-only/intake: `devflow-status`, `devflow-task`.
- New stage Skills: `devflow-design-plan`, `devflow-implement` (including read-only bug investigation), `devflow-review`, `devflow-deliver`.
- Canonical shared references: `skills/_shared/references/`.
- [Workflow design](docs/specs/issue-3-engineering-workflow-design.md) · [W1–W10 closure](docs/specs/issue-3-design-closure-w1-w10.md) · [L1–L6 closure](docs/specs/issue-3-l1-l6-closure.md) · [Skill contracts](docs/specs/issue-3-skill-contracts.md) · [Implementation plan](docs/plans/issue-3-implementation-plan.md) · [Acceptance plan](docs/validation/issue-3-acceptance-plan.md) · [Behavior evidence](docs/evidence/issue-3/behavior/README.md)

Support levels:

1. **Real-platform main path verified:** native status, Compatible labels, type, risk labels, labels, dependencies/sub-issues, parent/child, snapshot, label setup, Duplicate reference, and refusal/conflict paths.
2. **Implemented and locally verified, live write unverified:** native Issue Fields/risk-field writes, multi-account owner/takeover, read-only/triage/App/Actions credentials, deliberate unknown-create/partial-failure/concurrency, Windows-native, and Python 3.10.
3. **Not implemented or optional:** Projects/Status sync, release distribution, real-host/board/plugin E2E acceptance, and other hosts.

For risk, the real-verified combination is `native_status` + risk labels. Native Fields remains implemented but its live write is unverified; it is not silently recommended or migrated. No account-level Issue Fields are created.

A01–A28 have **not** been fully accepted. D10 covers representative main paths; blocked/unexecuted rows are recorded as limitations, not passes. Board enablement/observation and A09/A27 board acceptance remain Issue #6 end-to-end validation responsibilities. Do not treat `Done` or CI/merge facts as engineering acceptance. The v0.1 design record is preserved under [`docs/history/v0.1/`](docs/history/v0.1/).

## License

MIT License. See [LICENSE](LICENSE). Third-party source and text reuse remains subject to the upstream license and copyright notices; this project's MIT license does not replace upstream license review. No third-party implementation is vendored in this design.
