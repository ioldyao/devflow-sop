# Reference workflow research — initial notes

> Historical v0.1 record. Extended by the v0.2 source review at [../../research/reference-workflows-source-review.md](../../research/reference-workflows-source-review.md). Kept for design history.

Reviewed public upstream documentation and selected skill definitions on 2026-12-13. This is design research, not a benchmark, license audit or complete source review. No upstream implementation copied.

| Reference | Observed pattern | Proposed use | Avoid |
|---|---|---|---|
| [Superpowers](https://github.com/obra/superpowers/blob/main/README.md) | Composable design, planning, TDD, implementation and review skills | Native risk-scaled engineering contract; optional capability integration | Mandatory dependency or duplicated automatic triggers |
| [PRP README](https://github.com/Wirasm/prp/blob/development/README.md) | Issue-to-plan-to-PR, phase links, local per-project artifact store | Task readiness, artifact traceability, evidence-oriented delivery | Local-only authority, mandatory autonomous commit/PR, competing state |
| [PRP issue contract](https://github.com/Wirasm/prp/blob/development/.claude/skills/prp-issue-contract/SKILL.md) | Separate create/audit/update, minimum outcome contract, duplicate and prerequisite checks | Intake modes and read-only readiness assessment | Treating tracker content as authorization |
| [PRP issue delivery](https://github.com/Wirasm/prp/blob/development/.claude/skills/prp-issue/SKILL.md) | Risk-scaled delivery and independent review | Explicit stage outputs and revision-aware review | Unbounded autonomy or persistent coordinator requirement |
| [gstack](https://github.com/garrytan/gstack/blob/main/README.md) | Specialized skill entry points, review, QA, guarded delivery, host setup | Small skills, verification and installation lifecycle | Default full-pack install or conflicting hooks |
| [Agent Skills specification](https://agentskills.io/specification) | Candidate interoperability standard; detailed verification pending | Portable skill packaging | Assuming identical host behavior |
| [GitHub Issues docs](https://docs.github.com/en/issues) | Candidate platform for tasks, relationships and Projects | Native tracker and board | Duplicate independent state |

## General engineering lessons

A task discovery mechanism does not imply permission to execute it. A successful CI result does not prove an agent followed an SOP. An issue snapshot can become stale after a design change. A local checkpoint is not a remote recovery guarantee. A workflow improvement task should not take ownership of unrelated product tasks.

## Further research required

Pin upstream revisions and inspect actual skill triggers, output contracts, host installation and hooks, and license/notice requirements before reuse. Verify current GitHub API/CLI support and permissions for Projects, dependency relationships and sub-issues. Test a no-plugin baseline and a plugin coexistence case. No private project materials are needed or included.
