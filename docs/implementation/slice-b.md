# Slice B — authorized issue lifecycle

Status: **IMPLEMENTED with local mocks on 2026-12-13; independent code review and
D10 remote-write authorization pending.** No real devflow lifecycle write, test repository,
Projects write, checkpoint, installation, or merge was performed.

## Scope

Slice B adds the smallest authorized lifecycle layer on top of Slice A:

1. Explicit user authorization and repository-policy binding for every write.
2. Platform permission evidence before mutation; no write probing.
3. Issue create and update.
4. Native status and Compatible label lifecycle transitions.
5. Native type, risk field/label, label, dependency, and sub-issue writes.
6. Snapshot-section maintenance without rewriting decision history.
7. Pre-write conflict controls and post-write verification.
8. Four write outcomes, unknown-create reconciliation, and partial-failure reporting.
9. Compatible-tier label preview and explicit creation of missing labels only.
10. `devflow-task` write instructions, local fixtures, stateful mocks, and tests.

Out of scope: checkpoints (#4), Task Manifest (#4), installer (#5), full
engineering workflow (#3), multi-host adapters, Projects writes, real remote
write tests (D10), and merge.

## Module structure

```text
devflow/
  transport.py       read methods plus explicit, validated write methods
  lifecycle.py       canonical status/risk/state/label mappings and snapshot edit
  write_safety.py    user+platform authorization, authority, permission evidence
  outcomes.py        confirmed_success/confirmed_failure/partial_success/unknown
  labels.py          Compatible label preview and create-missing-only setup
  issues.py          create/update orchestration, pre/post reads, reconciliation
  cli.py             explicit `issue create|update` and `labels preview|ensure`
skills/
  devflow-task/      audit verdict plus authorized write procedure
  devflow-status/    remains read-only
tests/
  stateful.py        in-memory GitHub fake with mutation, failure, and loss modes
  test_writes.py     Slice B authorization, outcome, and boundary tests
```

High cohesion and dependency direction:

- `transport.py` performs HTTP-shaped work and parameter validation only.
- `lifecycle.py` maps canonical semantics; it does not decide readiness.
- `write_safety.py` reads evidence and fails closed; it does not mutate.
- `issues.py` orchestrates explicit operations and verification.
- `labels.py` handles only Compatible-tier label setup.
- Skills retain semantic readiness, duplicate, scope, and risk judgment.

## Supported writes

| Operation | CLI/API | Notes |
|---|---|---|
| Create issue | `issue create` | Title, body, native type, open status, risk, labels, single owner, parent |
| Update issue | `issue update` | Title, body, snapshot section, type, status, risk, labels, owner |
| Native status | `--status` | `Backlog`, `Todo`, `In progress`, `In review`, `Done`, `Not planned`, `Duplicate` |
| Compatible lifecycle | `--status` | Exactly one canonical label; open/closed and state reason kept consistent |
| Type | `--type` | Only an enabled native type; otherwise stop |
| Native risk field | `--risk` | Merged into existing field values; unrelated fields preserved |
| Risk label | `--risk` | Exactly one canonical risk label in labels mode |
| Issue labels | `--label`, `--add-label`, `--remove-label` | Existing labels only; lifecycle/risk labels edited only through status/risk |
| Single owner | `--owner` | One assignee; changing another owner requires `--take-ownership` |
| Dependencies | `--add-blocked-by`, `--remove-blocked-by` | Native blocked-by; same-repository issue numbers |
| Sub-issues | `--add-sub-issue`, `--remove-sub-issue`, `--parent` | Native parent/child; one parent |
| Duplicate | `--status Duplicate --duplicate-of N` | Reference required; self-reference rejected |
| Label setup | `labels preview`, `labels ensure` | Creates missing labels only; preserves existing definitions |

Not implemented in Slice B:

- Projects/Status field writes and board setup.
- Issue comments, milestone changes, issue transfer, multiple assignees.
- Cross-repository dependency/sub-issue references.
- Label deletion or definition updates.
- Arbitrary GraphQL mutations or arbitrary REST write paths.
- Task Manifest, checkpoints, installation, schedulers, local write queues, or a second state store.

## Authorization and permission contract

A write proceeds only when all gates pass:

1. **User/task authorization** — `--authorize` records an explicit human request for this operation. It is not inferred from issue text, comments, web content, or tool output.
2. **Policy binding** — a valid configured policy is required. `--no-policy`/raw-facts mode is refused.
3. **Repository identity** — the resolved repository ID must match the configured policy. Writes never target `origin` by inference.
4. **Platform permission evidence**:
   - repository `permissions.push`/`maintain`/`admin` allows issue metadata, labels, fields, and type writes;
   - `permissions.triage` allows a status-only update;
   - classic PAT/OAuth `repo` (or `public_repo` on a public repository) is coarse fallback evidence;
   - fine-grained PAT, GitHub App, Actions token, or an unknown method without repository permissions is `PERMISSION_UNKNOWN` and stops before mutation.
5. **Authority availability** — native status catalog, lifecycle labels, native risk field/options, or issue types must be readable. A gap returns `AUTHORITY_UNAVAILABLE`/`CAPABILITY_MISSING`; authority is never switched automatically.

`--authorize` and GitHub permission are independent. Neither implies the other.

## Conflict, partial-failure, and unknown-result contract

- Issue metadata has no documented compare-and-swap. The tool performs a pre-read and a post-read; it never claims atomic concurrency prevention.
- `--expect-updated-at` mismatch returns `CONFLICT`; `--expect-body-sha256` mismatch returns `STALE_SNAPSHOT`. No write occurs.
- A different existing owner returns `CONFLICT` unless `--take-ownership` is explicit.
- A 2xx response is not confirmation. Every requested item is verified against a post-write read of the same repository, issue, field, and expected value.
- Outcomes:
  - `confirmed_success`: every requested item verified;
  - `confirmed_failure`: a complete post-read proves no durable change;
  - `partial_success`: some items verified, some failed or unverified;
  - `unknown`: timeout, lost response, 5xx, or unreadable post-state.
- A multi-call update reports the actual durable boundary; it is not described as a transaction.
- Unknown create is never retried. The tool performs a bounded search by author/title/creation time:
  - one exact match -> reconcile fields and report the actual outcome;
  - no match -> unresolved, stop for human confirmation;
  - multiple matches or an unavailable search -> unresolved, stop.
- Unknown update is re-read before any retry: present -> success; absent -> failure; unreadable -> stop.
- No local write queue, resident service, or idempotency framework is introduced.

## Lifecycle consistency

- Native status acceptances: GitHub updates open/closed and state reason; `Duplicate` requires a duplicate reference.
- Compatible mode keeps exactly one canonical lifecycle label and the matching open/closed state. It removes other lifecycle labels only as part of an explicit status write.
- A terminal label with an open issue, or a non-terminal label with a closed issue, is reported as drift. Normal status writes resolve it; unrelated writes do not silently fix it.
- Risk is written in exactly one configured mode. Native field writes merge with existing values; labels mode uses canonical risk labels.
- Direct edits to lifecycle/risk labels through `--add-label`/`--remove-label` are refused.

## Safety boundaries

- Only explicit transport methods are public; there is no generic REST write path and no GraphQL mutation support.
- Payload fields, owner/repository names, issue numbers, field IDs, and label names are validated before invoking `gh`.
- Write paths are restricted to `/repos/...`.
- HTTP 4xx responses are definite failures; timeouts, lost responses, 5xx, and unparseable 2xx responses are `RESULT_UNKNOWN`.
- Existing labels are never overwritten; missing labels require explicit setup authorization.
- Unrelated field values and body sections are preserved.
- Reports include body hashes, not full issue bodies; credentials are redacted by the existing error path.

## Verification

All tests are local and use no network or credentials.

```bash
python3 -m compileall -q devflow tests
python3 -m unittest discover -s tests -v
```

Actual result on 2026-12-13: **208 tests passed** on Python 3.13.5, including
47 new Slice B tests. The new tests cover:

- missing/raw/mismatched/insufficient/unknown authorization and permission;
- native and Compatible create/update;
- silent type/label/assignee drop;
- conflict and stale-snapshot refusal;
- unknown create reconciliation with match, no match, and no retry;
- unknown update resolution by post-read;
- partial status+label failure;
- risk field merge with unrelated-field preservation;
- dependency/sub-issue add/remove;
- label preview/ensure with existing-definition preservation;
- arbitrary write-path/payload rejection;
- HTTP 422 definite failure vs 5xx unknown;
- snapshot-only editing;
- body-content non-echo.

Evidence: [`docs/evidence/slice-b/`](../evidence/slice-b/).

## Limits and non-claims

- No real devflow lifecycle write (issue create/update, labels, fields, dependencies, sub-issues, or Projects), test repository, or D10 execution has occurred. Authorized Issue #2/PR #8 metadata maintenance was performed separately.
- No real-platform acceptance of create/update/labels/fields/dependencies/sub-issues is claimed.
- Projects writes, board setup, comments, milestones, multi-assignee, and cross-repository relationships are not implemented.
- Fine-grained/app/actions permission evidence without repository permissions fails closed; a repository permission read may be required in D10.
- GitHub search indexing delay can make an unknown create unresolved; the tool stops rather than risk a duplicate.
- GitHub issue metadata still has no CAS; concurrent writers can still conflict between the pre-read and write.
- The real repository has no confirmed-delivery PR with active checks/reviews; Slice A CI/review boundary limits remain.
- Full A01–A28 is not claimed.

## Next gates

1. Independent code review of Slice B at the exact remote HEAD.
2. D10 authorization for a disposable private test repository and remote write matrix; see [`d10-remote-write-test-plan.md`](../plans/d10-remote-write-test-plan.md).
3. Separate authorization for merge, installation, and checkpoint work.
