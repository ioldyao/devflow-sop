# Issue #2 — implementation plan

Status: DRAFT for independent design review. No implementation is authorized. This plan is based on the approved v0.2 contract and the Issue #2 detailed design.

## 1. Goal

Deliver the smallest useful GitHub-native lifecycle layer:

- Project config and capability detection.
- Minimal GitHub transport for native reads/writes.
- Read-only project status.
- Issue Contract audit and readiness.
- Authorized issue creation/update and snapshot maintenance.
- Native, Projects, and Compatible capability levels.
- Conflict detection, partial-failure reporting, and recovery.
- Fact semantics that separate native events from engineering acceptance.

The plan does not implement checkpoints (#4), installation (#5), the full engineering workflow (#3), or host adapters (#5).

## 2. Design-stage completion vs implementation completion

Design-stage completion requires:

- The Issue #2 design and this plan are reviewed and approved.
- Open questions are resolved or explicitly deferred.
- The implementation vertical slice and test strategy are agreed.

Implementation completion requires separate authorization and evidence. This plan does not claim any implementation or acceptance scenario passed. A01–A28 remain unexecuted until executed on authorized fixtures.

## 3. Dependencies and authorization gates

| Gate | Status |
|---|---|
| Approved v0.2 design in `main` | Complete at `13e87b9...` |
| Issue #2 design review | Pending |
| Implementation authorization | Pending |
| D5 language spike approval | Pending |
| D10 test repository + remote write authorization | Pending |
| Task Manifest integration (#4) | Out of scope |
| Installation Manifest (#5) | Out of scope |

No code, test repository, or remote write test starts before the relevant authorization.

## 4. D5 bounded spike plan

### 4.1 Question

Which implementation language should the deterministic tools use: POSIX shell + `git`/`gh`/`jq`, or Python 3 standard library?

### 4.2 Scope

Implement or prototype the same four representative operations in both candidates, using local fixtures and mocks only:

1. Capability report from a saved JSON fixture.
2. Normalized issue-state read from a saved JSON fixture.
3. Project config validation and unknown-field handling.
4. Conflict/partial-write reporting from a simulated sequence.

No remote writes, no test repository, no production credentials.

### 4.3 Metrics

| Criterion | Measurement |
|---|---|
| Correctness | Fixture outputs match expected JSON |
| Readability | A maintainer can review the tool without a framework |
| Testability | Deterministic tests with no network |
| Error handling | Missing fields, malformed JSON, partial failure |
| Windows/WSL | Documented behavior and gaps |
| Startup cost | Acceptable for occasional commands |
| Dependency footprint | No package manager or third-party runtime beyond the language |
| Contribution barrier | A contributor can run the tests and change the tool |

### 4.4 Decision rule

- Prefer shell if the logic is thin, JSON handling remains safe, and Windows/WSL is acceptable.
- Prefer Python 3 stdlib if JSON/schema/conflict logic is materially safer and the runtime is available.
- Do not introduce Node, a package manager, a compiled binary, or a general CLI framework for the MVP.
- Record the result as a decision record or a decision section in the Issue #2 design.
- The spike does not block overall architecture approval.

### 4.5 Output

- A short comparison table.
- The chosen language for each tool class.
- Any tool that remains shell vs Python.
- Test commands and results.
- A recommendation for review.

## 5. Work breakdown

### Phase 0 — design review

Deliverables:

- Issue #2 design and this plan reviewed.
- Open questions resolved or deferred.
- Implementation authorization recorded in Issue #2.

No code.

### Phase 1 — config and capability detection (read-only)

Deliverables:

- `.devflow/config.json` schema validation.
- Repository identity and config discovery.
- Capability report: `gh` version, auth scopes, native statuses, types, fields, sub-issues, dependencies, Projects, board levels.
- No writes.

Tests:

- Valid/invalid config fixtures.
- Missing `gh`, missing scopes, missing native features.
- Compatible tier selection.
- Unknown schema/field handling.

### Phase 2 — transport read operations and normalized state

Deliverables:

- Minimal transport reads: repository, issue, issue list, statuses, types, fields, labels, sub-issues, dependencies, PR/check facts.
- Normalized state object.
- Bounded pagination and error mapping.

Tests:

- Mocked REST/GraphQL fixtures.
- Rate-limit/offline/auth errors.
- Statusless issue, missing field, missing dependency.
- No writes.

### Phase 3 — read-only status

Deliverables:

- Status command/skill output: native state, capability level, blockers, stale evidence, facts, next action.
- `--json` output for deterministic tools.
- No writes; verify `updatedAt`/body hash unchanged.

Tests:

- A24 read-only status.
- A18 capability detection.
- A27/A09 board/capability levels.
- A28 fact semantics.
- Statusless and blocked issues.

### Phase 4 — Issue Contract audit and readiness (read-only)

Deliverables:

- Problem/Why/Outcome/Acceptance extraction and validation.
- Readiness verdicts `READY`, `NEEDS_CONTRACT_WORK`, `BLOCKED`, `NO_ACTION`.
- Duplicate and prerequisite checks.
- Audit mode makes no writes.

Tests:

- A02 intake/read-only audit.
- Duplicate, blocked, unclear, ready fixtures.
- Template/contribution-rule discovery.
- Tracker text treated as untrusted.

### Phase 5 — authorized issue lifecycle writes

Deliverables:

- Create issue with native type/status/risk/labels/dependencies.
- Update issue body/snapshot and specific native fields.
- Status/type/field/label/dependency writes.
- Pre-write read, post-write read, conflict/partial-failure reporting.

Tests:

- Authorized create/update; unauthorized refusal.
- `CONFLICT`/`STALE_SNAPSHOT` on observed concurrent change.
- Status set + label failure → `PARTIAL_WRITE`.
- Issue update failure after a checkpoint (with #4 interface) → durable boundary report.
- Native automatic status transition accepted, not fought.
- No duplicate state.

### Phase 6 — board tier report and optional Projects

Deliverables:

- Native/Projects/Compatible selection and report.
- `lifecycle_available`, `task_list_available`, `board_available`, `board_verified`.
- Repository board setup guidance; no API creation claim.
- Optional Projects: project create/link/view/item add with `project` scope; Status sync guidance; no independent Project Status writes.

Tests:

- A09 board and capability levels.
- A25 Projects status sync.
- A27 active board claim.
- Projects scope missing → native/compatible fallback.
- Unmatched Project option → no issue status change, divergence reported.
- Compatible tier with only a filtered list → "no board available".

### Phase 7 — D5 spike

Deliverables:

- Four representative tool prototypes in a disposable workspace.
- Comparison table and recommendation.
- No remote writes; no test repository; no merged code unless separately approved.

This phase can run before Phase 1 if the language choice blocks tool implementation; it must not block design approval.

### Phase 8 — tests, evidence, and review package

Deliverables:

- Unit tests with local fixtures/mocks.
- Planned remote test matrix for after D10 authorization.
- Commands, exit codes, and results recorded.
- Explicit list of unexecuted scenarios.
- Review package for independent review.

No claim of acceptance unless executed on authorized fixtures.

## 6. Minimal vertical slice

### Slice A — read-only

Config + capability detection + native state read + read-only status + Issue Contract audit/readiness + board tier report + fact semantics.

This slice proves the native mapping and the tracker contract without writes.

### Slice B — authorized lifecycle

Create/update issue + native status/type/risk/labels/dependencies + snapshot maintenance + conflict/partial-failure reporting.

This slice proves the write contract without checkpoints, installation, or host adapters.

### Out of scope for both slices

- Task Manifest and checkpoint (#4).
- Installation Manifest and adapters (#5).
- Full engineering workflow (#3).
- Multi-host.
- Test repository and remote write tests.

## 7. Test strategy

### 7.1 Local mocks and fixtures

- JSON fixtures for repository, issue, statuses, types, fields, labels, dependencies, sub-issues, PRs, checks, and Projects.
- Mock transport that records calls and can inject errors.
- No network in unit tests.
- No credentials in fixtures.

### 7.2 Planned remote tests (after D10 authorization)

- Disposable private repository.
- Unique branch/label/field/project prefixes.
- Create/read/update/status/type/field/label/dependency/board scenarios.
- Cleanup only resources created by the test.
- Never run write tests against the public `devflow-sop` repository.

### 7.3 Acceptance mapping

| Scenario | Coverage |
|---|---|
| A01 | End-to-end feature/bug lifecycle is broader than Issue #2; partial coverage |
| A02 | Intake and read-only audit |
| A09 | Board and capability levels |
| A15 | Native status automation |
| A18 | Capability detection |
| A24 | Read-only status |
| A25 | Projects status sync |
| A27 | Active board claim |
| A28 | Fact semantics |

A01/A04/A05/A06/A07/A08/A10–A13/A16/A17/A19–A23/A26 are partially or fully outside Issue #2; they remain unexecuted.

## 8. Risks and rollback

| Risk | Mitigation |
|---|---|
| Preview API changes | Capability detection; compatible fallback |
| Missing scopes | Fail before writes; report exact scope |
| Board UI-only | Report `board_verified` only after observation |
| Projects sync off | Never write Project Status independently |
| Issue metadata race | Single owner; pre/post read; report conflict; no CAS claim |
| Partial writes | Post-write read; report durable boundary; idempotent retry only |
| Rate limits | Bounded queries/pagination; report reset |
| Installed plugin conflicts | Detect trigger conflicts; native fallback |
| Language choice | D5 spike; no general framework |
| Scope creep | Slice A/B only; no checkpoint/install/workflow |

Rollback:

- No destructive operations.
- Configuration and read-only tools can be disabled by removing the config or not invoking them.
- No database, migration, or hidden state to roll back.
- No force-push, branch deletion, or issue deletion.

## 9. Implementation acceptance criteria

An implementation may be considered complete only when:

- The design and plan are approved.
- Implementation authorization is recorded in Issue #2.
- Slice A and Slice B tests pass on local mocks.
- Authorized remote tests pass on a disposable fixture (D10 authorization).
- A02/A09/A15/A18/A24/A25/A27/A28 evidence is recorded.
- No unauthorized write, duplicate state, board overclaim, or CAS claim remains.
- Remaining acceptance scenarios are explicitly unexecuted.

Design-stage completion does not require implementation tests; it requires this plan and the design to be reviewed.

## 10. Open questions

- Final config schema fields and unknown-field policy.
- Transport operation names and normalized output shape.
- Whether to implement Slice A with shell or Python first.
- How `board_verified` is confirmed (explicit user confirmation vs observed screenshot/link).
- Whether Projects is supported in the first implementation or only the native/compatible tiers.
- How much of the Issue Contract extraction is deterministic vs skill judgment.
- Exact D5 spike timing relative to Phase 1.

## 11. Related documents

- [Issue #2 detailed design](../specs/issue-2-task-lifecycle-design.md)
- [Product requirements](../specs/product-requirements.md)
- [Architecture](../architecture/overview.md)
- [Acceptance](../validation/acceptance.md)
- [Decision record](../decisions/v0.2-decision-proposals.md)
- [Roadmap](../roadmap.md)
