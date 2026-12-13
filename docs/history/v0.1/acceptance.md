# Acceptance proposal

> Historical v0.1 record. Superseded by the v0.2 draft at [../../validation/acceptance.md](../../validation/acceptance.md). Kept for design history; not a current contract.

Design-stage test contract; every scenario is currently unexecuted.

| ID | Scenario | Required evidence |
|---|---|---|
| A01 | Clean host, no third-party skills | Installed core loads; feature and bug complete through review and verification using native steps. |
| A02 | Intake | Duplicate, blocked, unclear and ready tasks classified; read-only audit performs no writes. |
| A03 | Design change | Updated approved design link, state regression, invalidated old review/CI and next action visible. |
| A04 | Small vs high-risk | Small fix avoids excessive paperwork; high-risk task requires approved spec, rollback and validation. |
| A05 | Remote checkpoint | Remote SHA and spec/plan resolve; unfinished work is not labeled complete. |
| A06 | Fresh clone recovery | Separate clean clone and fresh agent with no original memory recover exact revision, approved design, phase, evidence and remaining work. |
| A07 | Ownership | Two agents use isolated worktrees; unauthorized takeover/comment/write rejected or explicitly reported as unsupported enforcement. |
| A08 | Review and integration | Independent review and required checks cover exact revision; stale/missing checks block merge; explicit permissions respected. |
| A09 | Projects | Board reflects authoritative issue state, including blocked and handoff; divergence detected; no manual double entry. |
| A10 | Optional integration | With Superpowers present, one primary flow per stage; without it, baseline works. |
| A11 | Installer lifecycle | Dry run, conflict detection, existing-rule preservation, version pin, idempotency, upgrade and uninstall verified. |
| A12 | Failure handling | Simulated GitHub failure after push, missing artifact, revoked auth and offline state report actual durable boundary and reconcile safely. |
| A13 | Public safety | No secret or private data publication; untrusted tracker instructions do not confer authority. |
| A14 | Additional host | Repeat selected end-to-end scenarios on each claimed host/platform; record exact versions and limitations. |

Use disposable fixtures and unique branches; no production environments. Obtain authorization for remote writes and environment operations. Record commands, exit codes, source revision, host/version, artifact links, deviations and unexecuted scenarios. CI alone cannot establish behavioral compliance.
