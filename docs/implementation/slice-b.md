# Slice B — authorized issue lifecycle

Status: **IMPLEMENTED and D10-tested on 2026-12-13.** D10 executed against two
disposable private repositories; integration status is tracked in Issue #2 and
PR #8. No Projects
write, checkpoint, installation, or merge was performed. Both D10 repositories
remain private because the token lacks `delete_repo`; test issues were closed
and created labels removed. Results:
[`docs/evidence/d10-20261213t143804z/matrix.md`](../evidence/d10-20261213t143804z/matrix.md).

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
engineering workflow (#3), multi-host adapters, and Projects writes. D10
representative remote writes were executed separately; their blocked/unexecuted
rows remain limitations.

## Current support levels

1. **Implemented and real-platform main path verified by D10:** native issue
   status and open/closed/state-reason transitions; Compatible label lifecycle;
   native type; risk labels under native lifecycle; issue labels; dependencies
   and sub-issues with stable identity; parent/child creation; snapshot
   maintenance; label preview/ensure; Duplicate reference; authorization,
   permission, identity, conflict, and snapshot refusals.
2. **Implemented and locally verified, live platform write unverified:** native
   Issue Fields/risk-field writes (POST-only, paginated read, unrelated-field
   preservation); multi-account owner/takeover; read-only/triage/App/Actions
   credential evidence; deliberate unknown-create reconciliation; controlled
   partial failure and concurrency; Windows-native and Python 3.10 execution.
3. **Not implemented or optional:** Projects/Status sync, board creation and
   board verification, installer, Task Manifest, checkpoints, full engineering
   workflow, and other hosts.

For risk, the real-platform-verified combination is `native_status` + risk
labels. Native Fields is implemented with local protection tests but its live
write was blocked in D10 because the account has no Issue Field definitions;
it is not silently recommended, not automatically migrated, and no account-level
field is created. Board enablement, observation, and A09/A27 board acceptance
remain Issue #6 end-to-end validation responsibilities.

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
| Native risk field | `--risk` | Non-destructive POST of only the target field; all pages read; unrelated fields verified and preserved |
| Risk label | `--risk` | Exactly one canonical risk label in labels mode |
| Issue labels | `--label`, `--add-label`, `--remove-label` | Existing labels only; lifecycle/risk labels edited only through status/risk |
| Single owner | `--owner` | One assignee; changing another owner requires `--take-ownership` |
| Dependencies | `--add-blocked-by`, `--remove-blocked-by` | Native blocked-by; same-repository issue numbers |
| Sub-issues | `--add-sub-issue`, `--remove-sub-issue`, `--parent` | Native parent/child; one parent |
| Duplicate | `--status Duplicate --duplicate-of N` | Reference required; self-reference rejected |
| Label setup | `labels preview`, `labels ensure` | Creates missing lifecycle/risk labels only; preserves existing definitions; semantic conflicts require explicit acceptance |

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
   - target-resource evidence is `repository.permissions`: `push`/`maintain`/`admin` allows issue metadata, labels, fields, type, and relationship writes; `triage` allows only a status-only update;
   - a classic PAT/OAuth `repo` or `public_repo` scope is **not** proof of target write access; without `repository.permissions` it is `PERMISSION_UNKNOWN`;
   - fine-grained PAT, GitHub App, Actions token, or an unknown method without repository permissions is also `PERMISSION_UNKNOWN` and stops before mutation;
   - user authorization, credential scope, target permission, and the post-write platform result are reported as separate layers.
5. **Authority availability** — native status catalog, lifecycle labels, native risk field/options, or issue types must be readable. A gap returns `AUTHORITY_UNAVAILABLE`/`CAPABILITY_MISSING`; authority is never switched automatically.

`--authorize` and GitHub permission are independent. Neither implies the other.

## Conflict, partial-failure, and unknown-result contract

- Issue metadata has no documented compare-and-swap. The tool performs a pre-read and a post-read; it never claims atomic concurrency prevention.
- `--expect-updated-at` mismatch returns `CONFLICT`; `--expect-body-sha256` mismatch returns `STALE_SNAPSHOT`. No write occurs.
- A different existing owner returns `CONFLICT` unless `--take-ownership` is explicit.
- A 2xx response is not confirmation. Every requested item is verified against a post-write read of the same repository, issue, field, and expected value.
- Update steps run in order. On the first definite failure or unresolved unknown, later steps are not attempted and are reported as `not_attempted`. Safety, permission, and identity failures stop immediately. The tool may read the post-state to classify the attempted step.
- Outcomes:
  - `confirmed_success`: every requested item verified;
  - `confirmed_failure`: no requested item is durable and no item remains unverified;
  - `partial_success`: some items verified, some failed, unverified, or not attempted;
  - `unknown`: no item verified and at least one is unresolved.
- A multi-call update reports the actual durable boundary; it is not described as a transaction.
- Unknown create is never retried. The tool performs a bounded search and checks repository identity, exact title, exact body, author, creation time, `total_count`, and `incomplete_results`:
  - one candidate -> record its number, field verification, and recovery evidence, but keep `attribution: unverified` and outcome `unknown`; a field match proves the candidate exists, not that this request created it;
  - no match, multiple matches, truncated/incomplete results, unknown author/repository/time/body, or an unavailable search -> unresolved, stop for human confirmation.
- Unknown update is re-read before any retry: present -> success; absent -> failure; unreadable -> stop.
- No local write queue, resident service, or idempotency framework is introduced.

## Lifecycle consistency

- Native status acceptances: GitHub updates open/closed and state reason; `Duplicate` requires a duplicate reference.
- Compatible mode keeps exactly one canonical lifecycle label and the matching open/closed state. It removes other lifecycle labels only as part of an explicit status write.
- A terminal label with an open issue, or a non-terminal label with a closed issue, is reported as drift. Normal status writes resolve it; unrelated writes do not silently fix it.
- Risk is written in exactly one configured mode. Native field writes are non-destructive: all field-value pages are read, only the target field is sent with `POST`, unsupported/incomplete shapes are refused, and every unrelated field is checked after the write. The replace-all `PUT` path is not exposed.
- Direct edits to lifecycle/risk labels through `--add-label`/`--remove-label` are refused.
- Dependencies and sub-issues use repository identity, issue number, and stable issue ID. Same-number issues from another repository are reported as foreign and are never treated as local relations. Ambiguous identity stops the relationship write.
- `--status Done` is a tracker mutation, not engineering review, validation, integration, release, or delivery acceptance.
- `Duplicate` verifies the target through the fixed GraphQL `Issue.duplicateOf` field; an unreadable reference is unverified, not success.
- A rejected write whose requested state is already satisfied is reported with `evidence.already_satisfied`; the HTTP rejection and attempted operation remain in evidence, and the result is not presented as a new successful write. Delivery gates remain Issue #3.
- Snapshot replacement accepts one `## Current snapshot` heading, optionally with a parenthetical date/qualifier. Fence tracking uses the actual marker character and length, so a shorter inner fence does not close a longer outer fence. An H1 or H2 heading ends the section. Unclosed fences, zero candidates, or multiple candidates are refused.
- Label setup is generated independently for lifecycle and risk authorities. Existing labels are preserved; `color_only` differences are warnings, while `semantic`/`unknown` definition conflicts require `--accept-existing-definitions` or stop with `CONFLICT`.
- The execution owner contract is checked on every update, including snapshot/lifecycle-only updates. Multiple assignees require explicit `--owner` plus `--take-ownership`; co-assignees are never removed silently.
- Naming the existing assignee does not turn a different authenticated actor into the self owner. A same-name request still requires explicit takeover; evidence distinguishes `self`, `explicit_override`, and `takeover`.
- The authenticated actor is credential identity, not an Agent session identity; an assignee is an execution-owner declaration, not session state. Shared-account agents still need workflow ownership discipline; detailed handoff is Issue #4. No session lock, database, or central scheduler is introduced.

## Safety boundaries

- Only explicit transport methods are public; there is no generic REST write path and no GraphQL mutation support.
- Payload fields, owner/repository names, issue numbers, field IDs, and label names are validated before invoking `gh`.
- Write paths are restricted to `/repos/...`.
- HTTP 4xx responses are definite failures; timeouts, lost responses, 5xx, and unparseable 2xx responses are `RESULT_UNKNOWN`.
- Existing labels are never overwritten; missing labels require explicit setup authorization. Semantic definition conflicts require explicit acceptance.
- Unrelated field values are preserved by a POST-only field update and post-write comparison; the destructive PUT endpoint is not used. Unrelated body sections are preserved.
- Reports include body hashes, not full issue bodies; credentials are redacted by the existing error path.

## Verification

All tests are local and use no network or credentials.

```bash
python3 -m compileall -q devflow tests
python3 -m unittest discover -s tests -v
```

Actual result on 2026-12-13: **252 tests passed** on Python 3.13.5, including
47 original Slice B tests plus 41 B1–B10 regression tests and two D10 API-shape regression tests plus one K1 already-satisfied regression test. Before the fixes,
the new regression file reproduced 28 failures/errors; after the fixes it
passes. The B2/B5/B10 supplements then reproduced 5 failures/errors before
their fixes. The evidence retains `b-regressions-before.log`,
`b-supplements-before.log`, and `b-regressions-after.log`. The tests cover:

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
- body-content non-echo;
- B1 classic scope alone does not authorize a write;
- B2 owner conflict on lifecycle/snapshot updates and multi-assignee takeover;
- B3 paginated field reads, non-destructive POST, unsafe-shape refusal, unrelated-field preservation;
- B4 foreign same-number relations and missing relationship identity;
- B5 incomplete/truncated/foreign/author/time/body create reconciliation;
- B6 stop-on-first-error and `not_attempted`;
- B8 independent lifecycle/risk label catalogs;
- B9 color-only vs semantic/unknown label conflicts;
- B10 dated, multiple, fenced, four-backtick, H1-boundary, unclosed-fence, and missing snapshot headings;
- B2 same-name owner conflict and explicit override;
- B5 candidate-versus-attribution separation.

Evidence: [`docs/evidence/slice-b/`](../evidence/slice-b/).

## Limits and non-claims

- D10 performed real create/update/labels/dependencies/sub-issues/Compatible lifecycle/type/risk-label writes in disposable private repositories. Native field writes were blocked because the test account has no Issue Field definitions; creating account-level fields was out of scope.
- Projects writes, account-level Issue Fields/Types, permission-denial/triage-only credentials, deliberate network-loss unknown-create, and controlled concurrent writes were not executed. See the D10 matrix for blocked/unexecuted rows.
- Full A01–A28 acceptance is not claimed.
- Projects writes, board setup, comments, milestones, multi-assignee, and cross-repository relationships are not implemented.
- Fine-grained/app/actions permission evidence without repository permissions fails closed; a repository permission read may be required in D10.
- GitHub search indexing delay can make an unknown create unresolved; the tool stops rather than risk a duplicate.
- GitHub issue metadata still has no CAS; concurrent writers can still conflict between the pre-read and write.
- The real repository has no confirmed-delivery PR with active checks/reviews; Slice A CI/review boundary limits remain.
- Full A01–A28 is not claimed.

## Next gates

1. Independent code review of Slice B at the exact remote HEAD.
2. Final integration review of the D10 matrix, including the retained private repositories and cleanup limitation; status is tracked in Issue #2/PR #8 and [`d10-remote-write-test-plan.md`](../plans/d10-remote-write-test-plan.md).
3. Separate authorization for merge, installation, and checkpoint work.
