# devflow-sop

An independent, GitHub-first software engineering workflow kit for AI coding agents.

**Status: design and research. No installable release or verified host compatibility yet.**

[简体中文](README.zh-CN.md) · [Product requirements](docs/specs/product-requirements.md) · [Architecture proposal](docs/architecture/overview.md) · [Roadmap](docs/roadmap.md) · [Issues](https://github.com/ioldyao/devflow-sop/issues)

## Why

A coding session should be disposable. A project should not be. Discover current work, understand approved designs, review evidence, and resume a remotely saved task on another machine without recovering an old chat or copying an entire workspace.

## Intended workflow

Intake → design → plan → implement → review → validate → integrate. Tasks may pause, resume, regress, or be handed off. Small fixes use a lightweight path; high-risk changes require an explicit design and evidence plan.

GitHub Issues hold current task state; Git holds versioned specifications, plans and recoverable checkpoints; PRs and CI hold integration and verification evidence. Projects is a synchronized board, not a competing state store.

## Independence

The core must operate without Superpowers, PRP, gstack, memory plugins, or a persistent coordinator. Optional integrations can enhance individual steps without changing the output contract. Host adapters and project policy are separate from the portable core. Support claims require actual tests.

## Getting started

Installation is not implemented yet. Follow the requirements and open issues to participate in the design. Do not run proposed commands as if they were released tooling.

## License

License selection is pending maintainer approval. Public visibility alone does not grant an open-source license. No third-party implementation is vendored in this initial design.
