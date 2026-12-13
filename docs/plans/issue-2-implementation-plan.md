# Issue #2 — implementation plan

Status: Slice A was independently reviewed at HEAD `0d8452d45bda45e0eff897331b6ea78d17b7ddb5`. Slice B write implementation, B1–B10 hardening, and K1–K4 final closure are complete. D10 representative real-platform validation was executed on 2026-12-13 in disposable private repositories. Integration/merge and Issue closure status are tracked in PR #8 and Issue #2. Installation, checkpoints, Task Manifest, and other phases remain unauthorized. This plan is based on the approved v0.2 contract and the Issue #2 detailed design. The D5 decision is recorded in [D5 — deterministic tool language](../decisions/d5-python-stdlib.md).

## 1. Goal

Deliver the smallest useful GitHub-native lifecycle layer:

- Project config, repository identity, and capability detection.
- Minimal GitHub transport for native reads/writes.
- Read-only project status.
- Issue Contract audit and readiness.
- Authorized issue creation/update and snapshot maintenance.
- Native, Projects, and Compatible capability levels.
- Conflict detection, unknown-result reconciliation, partial-failure reporting, and recovery.
- Fact semantics that separate native events from engineering acceptance.

The plan does not implement checkpoints (#4), installation (#5), the full engineering workflow (#3), or host adapters (#5).

## 2. Design-stage completion vs implementation completion

Design-stage completion requires:

- The Issue #2 design and this plan are reviewed and approved, including the G1–G8 revision.
- Open questions are resolved or explicitly deferred.
- The implementation vertical slice and test strategy are agreed.

Implementation completion requires separate authorization and evidence. The historical design-stage statement that A01–A28 were unexecuted is superseded by the current Issue #2/D10 evidence; A01–A28 are still not fully accepted, and blocked/unexecuted D10 rows are limitations. Local fixture evidence is not real GitHub platform acceptance.

## 3. Dependencies and authorization gates

| Gate | Status |
|---|---|
| Approved v0.2 design in `main` | Complete at `13e87b9...` |
| Issue #2 design review, including G1–G8 | Complete at `0d8452d...` |
| D5 local spike and decision | Accepted 2026-12-13; Python 3 stdlib, minimum 3.10 |
| Slice A implementation authorization | Authorized 2026-12-13 |
| Slice B write executor | Implemented; local tests and D10 main paths complete |
| D10 test repository + remote write authorization | Executed 2026-12-13; results in `docs/evidence/d10-20261213t143804z/matrix.md`; retained private repos need separately scoped deletion |
| Task Manifest integration (#4) | Out of scope |
| Installation Manifest (#5) | Out of scope |

No test repository or remote write test starts before the relevant authorization. Slice A read-only local tests and authorized real read-only GitHub queries are permitted. The D5 spike remains experiment evidence, not production code.

## 4. G1–G8 revision map

| Finding | Design/plan response | Planned phase |
|---|---|---|
| G1 — authority vs temporary failure | Explicit lifecycle/classification authority; capability states `supported`/`unsupported`/`unauthorized`/`unknown`/`temporarily_unavailable`; no automatic migration; board display separate | 2, 4, 7 |
| G2 — Compatible mode contract | Canonical lifecycle labels; one label; conflict/missing handling; close/reopen/Not planned/Duplicate semantics; label setup preview and explicit creation; no #5 dependency | 6, 7 |
| G3 — unknown/duplicate create | Write outcomes `confirmed_success`/`confirmed_failure`/`partial_success`/`unknown`; remote-fact reconciliation; no blind create retry | 3, 6 |
| G4 — permission capabilities | Auth-method-aware permission evidence; no classic-scope universal model; no write probing; user authorization and platform permission both required | 2, 6 |
| G5 — Skills-first boundary | Semantic Issue Contract/duplicate/prerequisite/risk/readiness judgment stays in the Skill; tools read, validate, query, operate, and read back; no fixed headings | 5 |
| G6 — repository identity | Config/ID/explicit target; remote/fork/upstream inspection; write target never guessed from `origin`; detector vs workflow-rule distinction | 2 |
| G7 — D5 before tool implementation | Local spike executed and recorded; Python 3 stdlib recommendation; no production code; no dual implementation | 1 |
| G8 — acceptance mapping | Partial Issue #2 sub-scenario mapping; mock vs platform distinction; A25 optional and non-blocking | 8 |

## 5. D5 bounded spike

### 5.1 Question

Which implementation language should the deterministic tools use: POSIX shell + `git`/`gh`/`jq`, or Python 3 standard library?

### 5.2 Scope executed

The spike implemented the same four representative operations in both candidates, using local fixtures and mocks only:

1. Capability report from a saved JSON fixture.
2. Normalized issue-state read from a saved JSON fixture.
3. Project config validation, unknown fields, and malformed JSON.
4. Conflict/partial-write reporting, including missing permission, unknown result, and pagination.

No remote writes, no test repository, no production credentials, and no live GitHub API calls.

### 5.3 Actual result

Full materials: [spike README](../spikes/d5-tool-language/README.md) and [actual results](../spikes/d5-tool-language/results.md).

- Seven fixture comparisons passed in three final runs; malformed JSON was rejected by both implementations.
- Observed single-run startup on the WSL2 host: shell 7–9 ms, Python 26–32 ms.
- Implementation size: shell 219 lines, Python 369 lines.
- Shell + jq is shorter but denser; a jq array-iteration mistake produced `unknown field: []` during development and was fixed.
- Python names the steps, exposes functions for unit tests, and gives a cleaner error surface.
- Both need `gh`/`git` for actual transport; language choice does not remove that dependency.

### 5.4 Decision and status

Decision: **Python 3 standard library** for deterministic tools, minimum Python **3.10**, tested on 3.13.5. Keep shell only for thin host wrappers. Do not maintain two implementations.

The decision is recorded in [D5 — deterministic tool language](../decisions/d5-python-stdlib.md). Slice A implementation is authorized. The spike source remains under `docs/spikes/d5-tool-language/` as historical experiment evidence, clearly separated from the production `devflow/` package; it is not promoted directly.

### 5.5 Decision rule

- Prefer shell only if the logic is thin, JSON handling remains safe, and Windows/WSL is acceptable.
- Prefer Python 3 stdlib if JSON/schema/conflict logic is materially safer and the runtime is available.
- Do not introduce Node, a package manager, a compiled binary, or a general CLI framework for the MVP.
- The accepted choice is recorded in the D5 decision record.

## 6. Work breakdown

### Phase 0 — design review

Completed:

- Issue #2 design and this plan reviewed, including G1–G8.
- Open questions resolved or explicitly deferred.
- D5 recommendation accepted.
- Slice A implementation authorization recorded in Issue #2.

### Phase 1 — D5 spike (executed and accepted)

Completed:

- Two minimal implementations and shared fixtures.
- Expected outputs and a comparison harness.
- Actual results, limitations, and decision.
- No network, no remote writes, no test repository.

The spike is not promoted to production code. Slice A uses a separate reviewed implementation under `devflow/`.

### Phase 2 — config, identity, and capability detection (read-only)

Deliverables:

- `.devflow/config.json` schema validation, including `lifecycle_authority`, classification mode, board tier, repository ID, and full name.
- Repository identity resolution: explicit target, config target, remotes/forks/upstreams, rename validation by ID.
- Capability report: `gh` version, auth method, permission evidence, native statuses, types, fields, sub-issues, dependencies, Projects, board levels.
- Capability state taxonomy and separate authority/display reporting.
- No writes.

Tests:

- Valid, invalid, unknown-field, and malformed config fixtures.
- Missing `gh`, missing permission evidence, unknown auth method.
- Native feature supported/unsupported/unauthorized/unknown/temporarily_unavailable.
- Repository ID mismatch, fork/upstream, rename-by-ID, ambiguous remotes.
- Compatible tier selection; authority mismatch does not auto-switch.
- Detector does not parse `AGENTS.md`/`CLAUDE.md`.

### Phase 3 — transport read operations and normalized state

Deliverables:

- Minimal transport reads: repository, issue, issue list/search, statuses, types, fields, labels, sub-issues, dependencies, PR/check facts.
- Normalized state object, including `status_conflict` and `unknown`.
- Bounded pagination and typed error mapping.
- Unknown-result and permission-evidence types, without write probing.

Tests:

- Mocked REST/GraphQL fixtures.
- Rate-limit/offline/auth/permission errors.
- Statusless issue, multiple lifecycle labels, missing type/field/dependency.
- Pagination complete/incomplete.
- No writes.

### Phase 4 — read-only status

Deliverables:

- Status command/skill output: configured authority, native state, capability level, permission evidence, blockers, stale evidence, facts, next action.
- `--json` output for deterministic tools.
- Explicit reporting of unknown/temporarily unavailable states.
- No writes; verify `updatedAt`/body hash unchanged.

Tests:

- A24 read-only status.
- A18 capability detection.
- A27/A09 board/capability levels.
- A28 fact semantics.
- Statusless, conflicted, blocked, and temporarily unavailable issues.
- Temporary failure does not change authority.

### Phase 5 — Issue Contract audit and readiness (read-only)

Deliverables:

- Semantic Issue Contract extraction support, not fixed-heading matching.
- Readiness verdicts `READY`, `NEEDS_CONTRACT_WORK`, `BLOCKED`, `NO_ACTION` produced by the Skill.
- Duplicate candidate listing by the tool; duplicate judgment by the Skill.
- Prerequisite analysis by the Skill; repository/prerequisite reads by the tool.
- Audit mode makes no writes.

Tests:

- A02 intake/read-only audit.
- Duplicate candidate, blocked, unclear, ready, and prose-only fixtures.
- Template/contribution-rule discovery.
- Tracker text treated as untrusted.
- Tool does not decide readiness or rewrite judgment into CLI rules.

### Phase 6 — authorized issue lifecycle writes

Deliverables:

- Create issue with native type/status/risk/labels/dependencies, after identity and permission preflight.
- Update issue body/snapshot and specific native fields.
- Status/type/field/label/dependency writes.
- Compatible-mode label setup preview and explicit creation of missing labels; no Issue #5 dependency.
- Pre-write read, post-write read, conflict detection, unknown-result reconciliation, partial-failure reporting.
- No blind create retry; no automatic authority switch.

Tests:

- Authorized create/update; unauthorized refusal.
- `CONFLICT`/`STALE_SNAPSHOT` on observed concurrent change.
- Status set + label failure → `PARTIAL_WRITE`.
- Create timeout → `RESULT_UNKNOWN`; remote query; no duplicate create.
- Update timeout → re-read before retry.
- 2xx/non-empty post-read without matching target repository, issue, field, and expected value → not confirmed; report `RESULT_UNKNOWN`/`PARTIAL_WRITE`.
- Missing permission evidence → fail before mutation.
- Permission unknown → `PERMISSION_UNKNOWN`; no write probe.
- Compatible label setup: preview, conflict check, preserve existing, create missing, read back.
- Native automatic status transition accepted, not fought.
- No duplicate state.

### Phase 7 — board tier report and optional Projects

Deliverables:

- Native/Projects/Compatible selection and report.
- `lifecycle_available`, `task_list_available`, `board_available`, `board_verified`.
- Repository board setup guidance; no API creation claim.
- Optional Projects: project create/link/view/item add with `project` scope; Status sync guidance; no independent Project Status writes.
- Board degradation does not change lifecycle authority.

Tests:

- A09 board and capability levels.
- A25 Projects status sync, optional; missing scope does not block native lifecycle.
- A27 active board claim.
- Projects scope missing → native/compatible display fallback, not authority migration.
- Unmatched Project option → no issue status change, divergence reported.
- Compatible tier with only a filtered list → "no board available".

### Phase 8 — tests, evidence, and review package

Deliverables:

- Unit tests with local fixtures/mocks.
- Original planned remote test matrix; actual D10 results are in `../evidence/d10-20261213t143804z/matrix.md`.
- Commands, exit codes, and results recorded.
- Explicit list of unexecuted scenarios and mock-vs-platform distinctions.
- Review package for independent review.

No claim of acceptance unless executed on authorized fixtures. Local/mock evidence is labeled separately from real GitHub platform evidence.

## 7. Minimal vertical slice

### Slice A — read-only

Config + repository identity + capability detection + native state read + read-only status + Issue Contract audit/readiness + board tier report + fact semantics.

This slice proves the native mapping and the tracker contract without writes.

### Slice B — authorized lifecycle

Create/update issue + native status/type/risk/labels/dependencies + snapshot maintenance + Compatible label setup + conflict/unknown/partial-failure reporting.

This slice proves the write contract without checkpoints, installation, or host adapters.

### Out of scope for both slices

- Task Manifest and checkpoint (#4).
- Installation Manifest and adapters (#5).
- Full engineering workflow (#3).
- Multi-host.
- Test repository and remote write tests.

## 8. Test strategy

### 8.1 Local mocks and fixtures

- JSON fixtures for repository, issue, statuses, types, fields, labels, dependencies, sub-issues, PRs, checks, and Projects.
- Mock transport that records calls and can inject errors, timeouts, lost responses, and permission failures.
- No network in unit tests.
- No credentials in fixtures.
- Explicit cases for unknown, partial, unauthorized, and temporarily unavailable.

### 8.2 Original planned remote tests (D10 executed 2026-12-13)

- Disposable private repository.
- Unique branch/label/field/project prefixes.
- Create/read/update/status/type/field/label/dependency/board scenarios.
- Permission-method checks without write probing.
- Cleanup only resources created by the test.
- Never run write tests against the public `devflow-sop` repository.

### 8.3 Acceptance mapping

Issue #2 contributes partial local evidence. It does not pass these scenarios by itself.

| Scenario | Issue #2 coverage | Status |
|---|---|---|
| A02 | Intake/read-only audit | Partial; local fixtures |
| A07 | Issue metadata conflict, single owner, no CAS claim | Partial; checkpoint CAS is #4 |
| A09 | Board/capability levels | Partial; board verification needs observation |
| A12 | Partial failure/recovery | Partial; checkpoint recovery is #4 |
| A15 | Native status automation | Partial; live behavior unverified |
| A16 | Native fields vs labels | Partial; one explicit mode; no live writes |
| A18 | Capability detection | Partial; read-only probes only |
| A19 | Tracker text untrusted | Partial; described, not adversarially tested |
| A22 | Repository identity | Partial; local metadata only |
| A24 | Read-only status | Partial; local fixtures only |
| A25 | Projects status sync | Optional; must not block native lifecycle; unexecuted |
| A27 | Active board claim | Partial; report only |
| A28 | Fact semantics | Partial; local reporting only |

A07/A12/A16/A19/A22 require additional implementation or platform evidence beyond Issue #2. A25 is optional. No mock result is claimed as real GitHub platform acceptance.

## 9. Risks and rollback

| Risk | Mitigation |
|---|---|
| Preview API changes | Capability detection; unknown-state reporting; no authority migration |
| Missing permission evidence | Fail before writes; report auth method and evidence; no write probing |
| Authority/display confusion | Separate config authority from board tier; no automatic fallback |
| Unknown create result | Remote-fact reconciliation; no blind retry; stop for confirmation |
| Repository identity ambiguity | Explicit/config target by ID; inspect remotes; never guess from origin |
| Compatible label conflict | Exactly one lifecycle label; conflict/unknown; preview and explicit setup |
| Issue metadata race | Single owner; pre/post read; report conflict; no CAS claim |
| Partial writes | Post-write read; report durable boundary; idempotent retry only |
| Rate limits/temporary failures | Bounded queries; report; no local queue; no authority migration |
| Installed plugin conflicts | Detect trigger conflicts; native fallback |
| Language choice | D5 accepted: Python 3 stdlib; no general framework; no dual implementation |
| Scope creep | Slice A/B only; no checkpoint/install/workflow |

Rollback:

- No destructive operations.
- Configuration and read-only tools can be disabled by removing the config or not invoking them.
- No database, migration, or hidden state to roll back.
- No force-push, branch deletion, or issue deletion.

## 10. Implementation acceptance criteria

An implementation may be considered complete only when:

- The design and plan are approved, including G1–G8.
- The D5 decision is accepted.
- Slice A implementation authorization is recorded in Issue #2.
- Slice A and Slice B tests pass locally; D10 executed representative remote main paths with blocked/unexecuted rows recorded.
- D10 disposable-fixture results are recorded; blocked/unexecuted rows are limitations, not passes.
- A02/A09/A15/A18/A24/A25/A27/A28 evidence is recorded, with partial scenarios labeled.
- A07/A12/A16/A19/A22 coverage is explicitly partial or completed where applicable.
- No unauthorized write, duplicate state, board overclaim, authority migration, or CAS claim remains.
- Remaining acceptance scenarios are explicitly unexecuted.

Design-stage completion does not require implementation tests; it requires this plan and the design to be reviewed.

## 11. Open questions

- Final config schema fields and unknown-field policy.
- Transport operation names and normalized output shape.
- How `board_verified` is confirmed (explicit user confirmation vs observed screenshot/link).
- Whether Projects is supported in the first implementation or only the native/compatible tiers.
- Exact tool/skill split for semantic Issue Contract extraction.
- The D5 spike directory is retained as historical evidence; do not promote its code.

## 12. Related documents

- [Issue #2 detailed design](../specs/issue-2-task-lifecycle-design.md)
- [D5 spike experiment](../spikes/d5-tool-language/README.md)
- [D5 actual results](../spikes/d5-tool-language/results.md)
- [D5 language decision](../decisions/d5-python-stdlib.md)
- [Slice A implementation](../implementation/slice-a.md)
- [Product requirements](../specs/product-requirements.md)
- [Architecture](../architecture/overview.md)
- [Acceptance](../validation/acceptance.md)
- [Decision record](../decisions/v0.2-decision-proposals.md)
- [Roadmap](../roadmap.md)
