# Slice A — read-only GitHub-native lifecycle

Status: **IMPLEMENTED and reviewed** on 2026-12-13. Slice A is read-only.
Slice B writes are implemented separately in [`slice-b.md`](slice-b.md) and
D10 representative real-platform validation was executed; installation,
checkpoints, Task Manifest, and the remaining phases remain unimplemented or
unauthorized. Slice A itself remains read-only.

## Scope

Slice A implements:

1. Project config loading, validation, and an effective read-only view.
2. Current/target repository identity, remotes, fork/upstream, and ID validation.
3. Minimal read-only GitHub transport over `gh api` REST/GraphQL.
4. Capability discovery, permission evidence, typed errors, and bounded pagination.
5. Normalization of lifecycle, type, risk, dependencies, sub-issues, milestone,
   PR, and CI facts.
6. Native/Projects/Compatible capability reporting without changing authority.
7. `devflow-status` read-only Skill.
8. `devflow-task` read-only audit/readiness evidence Skill.
9. Local fixtures, a mock transport, and no-network unit tests.
10. This document and real read-only evidence.

## Module structure

```text
devflow/
  __init__.py          minimum Python version, package version
  __main__.py          python3 -m devflow entry point
  cli.py               small explicit argparse commands; no plugin framework
  config.py            raw config, validation result, effective view
  identity.py          remote parsing, target resolution, repository ID checks
  transport.py         read-only gh REST/GraphQL transport and pagination
  capabilities.py      capability states, permission evidence, board levels
  normalize.py         lifecycle/type/risk/dependencies/sub-issues/milestone
  status.py            read-only status, PR/CI facts, signals
  audit.py             Issue Contract structure and duplicate-candidate evidence
  errors.py            typed error codes and safe detail
skills/
  devflow-status/SKILL.md
  devflow-task/SKILL.md
tests/                 unittest suite, fixtures, MockTransport
examples/devflow-sop/  example project config using the real repository ID
```

No third-party Python packages. No web framework, general CLI framework, Provider
framework, Adapter framework, database, scheduler, or background service.

## Minimum Python version

The D5 decision sets **Python 3.10** as the minimum. The implementation uses only
3.10-compatible language and standard-library features. It was executed on Python
3.13.5; Python 3.10 itself was not available on the test host.

## CLI

```bash
python3 -m devflow config validate --config <path> --json
python3 -m devflow identity --config <path> --json
python3 -m devflow capabilities --config <path> --sample-issue <n> --json
python3 -m devflow status --config <path> --json              # project overview
python3 -m devflow status --config <path> --issue <n> --json  # single issue
python3 -m devflow audit --config <path> --issue <n> --json
python3 -m devflow audit --config <path> --issue <n> --search-term <term> --json
python3 -m devflow manifest validate <manifest-path> --identity-json <identity.json> --json
python3 -m devflow checkpoint --plan --config <path> --issue <n> --remote <name> --path <file> --json
python3 -m devflow checkpoint --apply --mode local --config <path> --issue <n> --remote <name> --path <file> --authorize-commit --json
python3 -m devflow resume --config <path> --issue <n> --remote <name> --fetch-authorized --fetch-ref refs/devflow/fetch/<task> --json
```

`--config` defaults to `<repo-root>/.devflow/config.json`. `--no-policy` is the explicit raw-facts mode for an intentional `--repo` target with no matching policy. `--no-policy` never borrows the mismatched project policy.

All commands are read-only. The transport exposes only REST GET and GraphQL query
methods; a GraphQL mutation is refused before `gh` is invoked.

## S1–S5 regression constraints

| ID | Constraint | Implementation | Tests |
|---|---|---|---|
| S1 | Risk normalization obeys `classification.mode`; no ignored config or automatic switch | `normalize_risk` reads native fields only in `native_fields` mode and labels only in `labels` mode; missing, conflict, unavailable are distinct | `RiskTests` |
| S2 | Unknown dependencies/sub-issues are not empty/zero | `normalize_dependencies` and `normalize_sub_issues` use `state=unknown` with `total=None`; confirmed empty is `state=known` | `RelationshipTests`, `IssueNormalizationTests`, `StatusTests` |
| S3 | Known credential type is not permission granted | Capability report records per-resource/operation permission evidence and maps 403/scope errors to `denied`/`unauthorized`; no write probes | `CapabilityTests.test_projects_permission_is_not_a_grant`, `AuthParsingTests`, `ReadOnlyGuardTests` |
| S4 | HTTP 2xx or non-empty post-read status does not confirm a write contract | No write executor exists in Slice A. Slice B must verify target repository, issue, field, and expected value; this constraint is carried forward in the plan | Deferred; no writer implementation |
| S5 | Config validation must not lose user configuration | `ConfigResult` keeps `raw`, validation errors/warnings, and `effective` separate; loader never writes | `ConfigTests.test_loader_does_not_rewrite_user_config`, `test_unknown_field_is_preserved_and_reported` |

## H1–H10 review fixes

| Finding | Disposition |
|---|---|
| H1 GraphQL read-only boundary | Removed arbitrary GraphQL document input. Only allowlisted operations exist: `issue_fields`, `projects`, `repository_node`, `issue_node`, `issue_closing_prs`, `pull_request_review_decision`, and `issue_duplicate_of`. Arbitrary documents, comments, mutations, subscriptions, and unknown operations are rejected before subprocess execution. |
| H2 CI completeness | Check runs use bounded object pagination with `total_count`; a short/truncated collection is not complete. Commit status contexts are read separately. `ci_green` is observed-only; `required_checks` stays `unknown`; actual SHA is recorded. |
| H3 review exact HEAD | Reviews are grouped by reviewer and filtered to `commit_id == current head`; latest current-head state per reviewer wins; old-SHA approvals are historical; changes requested/dismissed block approval; incomplete review pages are unknown; reviewer independence is `unverified`. |
| H4 PR association identity | Timeline cross-references retain source repository, PR number/URL, association type, and support state. Only same-repository PRs are fetched. `closedByPullRequestsReferences` supplies confirmed delivery associations; ordinary cross-references are not treated as delivery. Cross-repository associations are unsupported, not reinterpreted as local same-number PRs. |
| H5 project status | `status` without `--issue` returns a bounded project overview: open issues, lifecycle groups, known/unknown classification, assignees, dependencies sample, open PRs, pagination, and next-step facts. It does not deep-query every issue; blockers are sampled and marked complete/partial/unknown. |
| H6 sensitive output | Git remote URLs are stripped of credential-bearing userinfo/query/fragment before output; the conventional `git@` SSH user is preserved and `url_redacted` is recorded. Error and GraphQL messages are redacted. Synthetic credential fixtures prove secrets do not appear in normal or error output. |
| H7 repository policy | Config path resolves relative to `--repo-root`. Explicit `--repo` targets are probed by identity, but policy queries refuse a mismatched repository ID unless a matching config or `--no-policy` raw-facts mode is used. Raw mode reports lifecycle authority as `none`. |
| H8 pagination completeness | Timeline, issue lists, PR lists, reviews, check runs, commit statuses, field values, dependencies, sub-issues, labels, and closing references carry complete/truncated flags. Partial data is never promoted to a complete fact. PR association detail is bounded to 10 and reports truncation. |
| H9 multilingual duplicate search | The Skill can supply multilingual `--search-term` values; the tool performs a bounded query and does not add an NLP dependency. States distinguish `known`, `no_candidates`, `not_run`, `incomplete` (`incomplete_results=true`), and `unknown`. |
| H10 config validation | Invalid JSON types, unhashable enum values, malformed full names, duplicate risk values, Projects owner/number mismatch, authority/tier mismatch, and duplicate JSON keys return stable config errors. Null project fields are allowed. Raw config is preserved and never rewritten. |

## J1–J6 final review fixes

| Finding | Disposition |
|---|---|
| J1 GraphQL variable contract | Each fixed operation has an allowlist of variable names, required fields, and types. Extra, missing, mistyped, or conflicting variables are rejected before subprocess. The generic public GraphQL document entry point was removed. |
| J2 review semantics | Reviews are aggregated across revisions per reviewer. Exact-head approvals, historical approvals, unresolved changes requested (including older revisions), dismissed reviews, native `reviewDecision`, and unverified reviewer independence are separate. COMMENTED/PENDING reviews do not clear an earlier CHANGES_REQUESTED; unknown review states make the review fact unknown. |
| J3 sensitive output | Full `Authorization` / `Proxy-Authorization` values are redacted, not just the scheme. Redaction happens before truncation. Unclassified API errors contain no raw stdout/stderr, only status/returncode/error-class. Synthetic bearer/basic/truncation tests. |
| J4 risk options | Native risk values map through configured `classification.risk_options` to canonical Lightweight/Standard/High-risk semantics. Raw value(s) remain separate. Unmapped/unexpected/ambiguous/conflicting values are not known. Merged custom/default option values must be unique. |
| J5 compatible drift | For labels authority, native open/closed state is compared with terminal/non-terminal lifecycle labels. Closed+in-progress and open+done report drift/unknown; no label or issue write is attempted. |
| J6 404 semantics | Only documented feature-level 404s (planning statuses, issue types) are `unsupported`. Ambiguous 404s on issue-scoped or GraphQL capabilities are `unknown`, with evidence that missing/not-visible/unsupported cannot be distinguished. No write probes. |

## Unit tests

Command:

```bash
python3 -m unittest discover -s tests -v
```

Actual result: **161 tests passed** in 0.097 s on Python 3.13.5 (`OK`). The suite
covers config, identity, transport errors/pagination/read-only guard, capability
states, S1/S2 normalization, facts, audit, prompt-injection text handling, and CLI
config validation. No network is used.

## Real GitHub read-only verification

Commands were run against `ioldyao/devflow-sop` with the existing authorized
`gh` credential. Every command was a GET or GraphQL query; no mutation, issue
write, label setup, Projects write, or permission-probing write was performed.
Evidence files: `docs/evidence/slice-a/`; command log and exit codes:
`docs/evidence/slice-a/commands.log`.

Environment:

- Python 3.13.5
- gh 2.46.0
- WSL2, Linux 6.6.87.2-microsoft-standard-WSL2

Results (7 commands, all exit 0):

- `config`: valid; repository `ioldyao/devflow-sop`, ID `R_kgDOWREKBA`,
  lifecycle authority `native_status`, classification `native_fields`, board tier
  `native`.
- `identity`: target from config; origin `ioldyao/devflow-sop`; no upstream/fork;
  repository ID matches; origin URL is sanitized (the conventional `git@` SSH user is preserved) and `url_redacted` records whether credential-bearing content was removed.
- `capabilities`: planning statuses 7 supported, issue types 3 supported, labels
  supported (10 on first page), issue fields supported but count 0, sub-issues
  supported (0 on sample issue), dependencies supported (0), Projects unauthorized
  (missing `read:project`), repository board unknown/unverified. All collected
  lists are complete; Projects and board are not.
- project `status`: 5 open issues, all `Backlog`; type/risk unknown/not collected;
  5 unassigned; blockers sampled 5, state complete, 0 blocked; 1 open draft PR
  (#8); issue and PR pagination complete; risk native fields were not deep-queried.
- Issue #2 `status`: lifecycle `Backlog`; type and risk unknown; dependencies and
  sub-issues known empty; PR #8 is a same-repository **cross-reference**, not a
  confirmed delivery association; confirmed delivery PRs = 0. PR-ready, CI,
  merged, and review facts are therefore `none`; required checks are `unknown`;
  validation evidence is `not_evaluated`.
- Issue #2 `status --no-policy`: `policy_mode: raw`; lifecycle authority `none`;
  native status `Backlog` shown as a raw fact; no mismatched project policy is
  applied.
- Issue #2 `audit` with multilingual `--search-term 生命周期 --search-term 状态`:
  headings/keyword hints present; duplicate search state `no_candidates`;
  `semantic_verdict` remains `not_evaluated_by_tool`.

The PR/CI/review evidence is deliberately not presented as a full pass: PR #8 is
not a confirmed delivery association, the repository has no check runs or legacy
status contexts, and required-check configuration was not queried. This is the
real limitation, not a green result.


## Acceptance mapping

Issue #2/Slice A contributes local and real read-only evidence only. It does not
claim a full A01–A28 pass.

| Scenario | Slice A coverage | Status |
|---|---|---|
| A02 | Intake/readiness evidence; semantic verdict by Skill | Partial |
| A07 | Issue metadata conflict, single owner, no CAS claim | Partial; checkpoint CAS is #4 |
| A09 | Board/capability levels | Partial; board unverified |
| A12 | Partial-failure/unknown reporting | Partial; checkpoint recovery is #4 |
| A15 | Native status read | Partial; live write automation untested |
| A16 | Native fields vs labels authority | Partial; no live field write |
| A18 | Capability detection | Partial; read-only probes |
| A19 | Tracker text as untrusted | Partial; prompt-injection text test |
| A22 | Repository identity | Partial; local metadata + read-only API |
| A24 | Read-only status | Partial; real issue read |
| A25 | Optional Projects sync | Optional; missing scope, unexecuted |
| A27 | Active board claim | Partial; report only, no claim |
| A28 | Fact semantics | Partial; PR/CI facts separated |

A07/A12/A16/A19/A22 need additional implementation or platform evidence.
A25 is optional and does not block native lifecycle. Mock/local results are not
real GitHub platform acceptance.

## Limitations and next step

- Python 3.10 was not executed; 3.13.5 was.
- Windows-native behavior was not tested.
- No Slice B write executor, test repository, or D10 remote write test.
- Repository board is UI-only and remains unverified.
- Projects is unavailable with the current credential and remains optional.
- Issue fields are supported but no fields are defined in the repository, so the
  configured Risk field is absent.
- Next: independent code review of Slice A. Do not start Slice B without separate
  authorization.
