# devflow-sop

An independent, GitHub-first software engineering workflow kit for AI coding agents.

**Status: v0.2 design draft under independent review. No implementation, installable release, or verified host compatibility yet.**

[简体中文](README.zh-CN.md) · [Product requirements](docs/specs/product-requirements.md) · [Architecture](docs/architecture/overview.md) · [Acceptance](docs/validation/acceptance.md) · [Roadmap](docs/roadmap.md) · [Decisions](docs/decisions/v0.2-decision-proposals.md) · [Research](docs/research/github-native-capabilities.md) · [Issues](https://github.com/ioldyao/devflow-sop/issues)

## Why

A coding session should be disposable. A project should not be. Discover current work, understand approved designs, review evidence, and resume a remotely saved task on another machine without recovering an old chat or copying an entire workspace.

## Intended workflow

Intake → design → plan → implement → review → validate → integrate. Tasks may pause, resume, regress, or be handed off. Small fixes use a lightweight path; high-risk changes require an explicit design and evidence plan.

GitHub Issues hold native lifecycle state; Git holds versioned specifications, plans, recoverable checkpoints, and recovery metadata; PRs and CI hold integration and verification facts. Repository boards and optional Projects provide board views, not competing state stores.

## Independence

The core must operate without Superpowers, PRP, gstack, memory plugins, or a persistent coordinator. Optional integrations can enhance individual steps without changing the output contract. Host adapters and project policy are separate from the portable core. Support claims require actual tests.

## Getting started

Installation is not implemented yet. The current v0.2 documents are in independent design review; they do not authorize implementation or release. Follow the requirements, decisions, and open issues to participate in the design. Do not run proposed commands as if they were released tooling. The v0.1 design record is preserved under [`docs/history/v0.1/`](docs/history/v0.1/).

## License

MIT License. See [LICENSE](LICENSE). Third-party source and text reuse remains subject to the upstream license and copyright notices; this project's MIT license does not replace upstream license review. No third-party implementation is vendored in this design.
