# Slice A — read-only GitHub-native lifecycle

Status: **IMPLEMENTED for independent code review** on 2026-12-13. Slice A is
read-only. Slice B writes, installation, checkpoints, remote write tests, and
merge are not implemented or authorized.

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
python3 -m devflow status --config <path> --issue <n> --json
python3 -m devflow audit --config <path> --issue <n> --json
```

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

## Unit tests

Command:

```bash
python3 -m unittest discover -s tests -v
```

Actual result: **66 tests passed** in 0.049 s on Python 3.13.5 (`OK`). The suite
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

Results:

- `config`: exit 0; valid; repository `ioldyao/devflow-sop`, ID `R_kgDOWREKBA`,
  lifecycle authority `native_status`, classification `native_fields`, board tier
  `native`.
- `identity`: exit 0; target from config; origin `ioldyao/devflow-sop`; no
  upstream; not a fork; repository ID matches.
- `capabilities`: exit 0; planning statuses 7 supported, issue types 3 supported,
  issue fields supported but count 0, labels supported, sub-issues supported (0 on
  sample issue), dependencies supported (0), Projects unauthorized (missing
  `read:project`), repository board unknown/unverified.
- `status` for Issue #2: exit 0; lifecycle `Backlog`; issue type unknown; risk
  unknown because the configured Risk field is absent; dependencies and
  sub-issues known empty; linked PR #8 is draft, so PR-ready is false; no check
  runs, so CI is `none` (not green); PR not merged; review approval false;
  validation evidence `not_evaluated`.
- `audit` for Issue #2: exit 0; headings and keyword hints present; duplicate
  candidates returned Issue #1; `semantic_verdict` remains
  `not_evaluated_by_tool`.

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
