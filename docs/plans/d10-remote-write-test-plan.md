# D10 — remote write test plan (executed 2026-12-13)

Status: **EXECUTED** on 2026-12-13 under run ID
`d10-20261213t143804z` against two disposable private repositories. Results:
[`docs/evidence/d10-20261213t143804z/matrix.md`](../evidence/d10-20261213t143804z/matrix.md).
The repositories remain private because the existing token lacks `delete_repo`;
test issues were closed and the created `devflow:*` labels were deleted. No
scope was expanded. This document remains the plan of record.

## 1. Purpose

Validate the Slice B write contract against GitHub in a disposable private
repository, with real credentials and permissions, without touching
`ioldyao/devflow-sop` or any other existing repository.

This plan distinguishes:

- **local evidence** (mocks): outcome logic, loss/partial behavior, payload validation;
- **D10 evidence** (real platform): API acceptance, permission behavior, native
  status/type/field/dependency/sub-issue semantics, and post-write reads.

## 2. Authorization gates

Execution starts only when the human explicitly authorizes:

1. creating one disposable private repository;
2. creating labels, issues, dependencies, and sub-issues inside it;
3. deleting that repository (or an approved alternative cleanup) after evidence capture;
4. using the selected credential and test account.

No authorization from this document, a Skill, an Issue body, or a prior task
carries over. D10 never writes to `devflow-sop`, never creates a public test
repository, never reuses an existing repository, and never changes organization
or user-level issue fields/types.

## 3. Environment

| Item | Requirement |
|---|---|
| Repository | New private repository, unique name `devflow-d10-<UTC timestamp>-<random>` |
| Foreign-identity repository | Optional second private repository, only with separate authorization; used for D10-B4a |
| Owner | Test account or organization where the executor has admin |
| Pre-check | `gh repo view <owner>/<name>` must return 404 before creation |
| Credential | Dedicated fine-grained PAT or `gh` login with Issues write, Metadata read, Contents read; no Projects scope needed |
| Permission evidence | Repository `permissions.push=true` or equivalent; capture auth method and evidence |
| Tool revision | Exact remote HEAD of the Slice B branch; record full SHA |
| Network | Normal GitHub; no proxy or credential tricks |
| Cleanup credential | Delete-repository capability, or an approved manual cleanup path |

Use a dedicated credential. Do not reuse a production token. Do not print the
token or place it in evidence.

## 4. Test data conventions

- All issue titles start with `[D10 <run-id>]`.
- All labels created by setup carry a `d10-<run-id>-` prefix or use the canonical
  `devflow:*` labels only inside the disposable repository.
- All test bodies avoid secrets, personal paths, and private project data.
- Record issue numbers, label names, and timestamps in the evidence log.
- Never run the matrix against `devflow-sop` or another repository.

## 5. Matrix

### 5.1 Refusals (must perform no write)

| ID | Scenario | Expected |
|---|---|---|
| D10-R1 | Write without `--authorize` | `POLICY_REFUSED`; no write call |
| D10-R2 | Write with `--no-policy` | `POLICY_REFUSED`; no write call |
| D10-R3 | Config repository ID points to another repository | `IDENTITY_MISMATCH`; no write call |
| D10-R4 | Credential with read-only access, if available | `PERMISSION_DENIED` or `PERMISSION_UNKNOWN`; no write call |
| D10-R5 | Status not in native catalog | `UNSUPPORTED`; no write call |
| D10-R6 | Native risk field missing | `CAPABILITY_MISSING`; no write call |
| D10-R7 | Duplicate status without reference | `POLICY_REFUSED`; no write call |
| D10-R8 | Direct lifecycle-label add/remove | `POLICY_REFUSED`; no write call |
| D10-R9 | `--expect-updated-at` stale value | `CONFLICT`; no write call |
| D10-R10 | `--expect-body-sha256` stale value | `STALE_SNAPSHOT`; no write call |

### 5.2 Label setup

| ID | Scenario | Expected |
|---|---|---|
| D10-L1 | Preview with empty label set | All lifecycle/risk labels reported missing; no writes |
| D10-L2 | Ensure with authorization | Missing labels created; each read back; existing labels untouched |
| D10-L3 | Re-run ensure | No duplicate creation; outcome confirmed success |
| D10-L4 | Existing label with a custom color/description | Preserved, not overwritten; preview reports the difference |

### 5.3 Create

| ID | Scenario | Expected |
|---|---|---|
| D10-C1 | Minimal create with title/body and search terms | `confirmed_success`; post-read title/body match |
| D10-C2 | Native create with type, open status, risk field, label, owner | Every field verified by post-read |
| D10-C3 | Compatible create with status/risk labels | Exactly one lifecycle label and one risk label |
| D10-C4 | Create with parent issue | Parent's sub-issue list contains the new issue |
| D10-C5 | Known duplicate candidate without acknowledgement | `POLICY_REFUSED`; no create |
| D10-C6 | Known duplicate candidate with acknowledgement | Exactly one issue created |
| D10-C7 | Terminal initial status | `POLICY_REFUSED`; no create |
| D10-C8 | Create with an unavailable type | `UNSUPPORTED`; no create |

Unknown/lost create responses are **not** forced in D10 by network manipulation;
they remain covered by local stateful tests. If the API returns an unexpected
unknown naturally, the tool must reconcile and must not retry the create.

### 5.4 Update and lifecycle

| ID | Scenario | Expected |
|---|---|---|
| D10-U1 | Title update | Post-read title matches |
| D10-U2 | Snapshot-only update | Only `## Current snapshot` changes; decision log preserved |
| D10-U3 | Native status sequence: Backlog -> Todo -> In progress -> In review -> Done | Each status and open/closed state verified |
| D10-U4 | Reopen: Done -> Todo | Open state and reopened reason verified |
| D10-U5 | Not planned | Closed with not-planned reason |
| D10-U6 | Duplicate with reference | Closed as duplicate with the reference accepted |
| D10-U7 | Compatible status sequence and reopen | Exactly one lifecycle label; open/closed consistent |
| D10-U8 | Native type update | Post-read type matches |
| D10-U9 | Native risk update | Target option verified; unrelated field values preserved |
| D10-U10 | Risk label update | Exactly one risk label remains |
| D10-U11 | Existing label add/remove | Only requested labels change |
| D10-U12 | Single owner and takeover | Assignee verified; a different existing owner requires `--take-ownership` |
| D10-U13 | Add/remove blocked-by | Relationship verified through the dependency read |
| D10-U14 | Add/remove sub-issue | Relationship verified through the sub-issue read |
| D10-U15 | Status set succeeds, label operation fails | `partial_success`; actual durable boundary reported |
| D10-U16 | Concurrent edit between pre-read and write, if reproducible | Post-read detects divergence; report the actual state; no CAS claim |

### 5.5 Safety

| ID | Scenario | Expected |
|---|---|---|
| D10-S1 | Error output and reports | No token, Authorization header, or full body echoed |
| D10-S2 | Existing labels and field values | Not overwritten by unrelated writes |
| D10-S3 | Repository identity after redirect/rename, if reproducible | ID mismatch reported; no write to the wrong target |
| D10-S4 | All calls | Only `/repos/<test repo>/...` write paths; no arbitrary GraphQL mutation |


## 5.6 B1–B10 contract verification additions

These rows verify the platform behavior that the local regression suite cannot
prove. They are required in addition to the earlier matrix.

| ID | Scenario | Expected |
|---|---|---|
| D10-B1a | Classic PAT/OAuth `repo` scope with no readable `repository.permissions` | `PERMISSION_UNKNOWN`; no write |
| D10-B1b | Target `repository.permissions.push=true` | Evidence shows push; operation may proceed |
| D10-B1c | Status-only update with triage but no push | Status may proceed; non-status operations are denied |
| D10-B2a | Update owned by another actor without `--owner`/takeover | `CONFLICT`; no write |
| D10-B2b | Multi-assignee issue with `--owner N --take-ownership` | Single owner applied; other assignees removed only under explicit takeover |
| D10-B2c | Snapshot-only update on another owner's issue | `CONFLICT`; no write |
| D10-B3a | Issue with multiple field-value pages (or at least two unrelated field values) | All pages read; only target field POSTed; unrelated values unchanged |
| D10-B3b | Existing field with an unsupported shape or incomplete page | `CAPABILITY_MISSING`; no write |
| D10-B3c | POST field-value update on an existing single-select value | Platform behavior recorded; target value and unrelated values verified. If GitHub does not update the existing value via POST, record the failure and do not fall back to destructive PUT |
| D10-B4a | Same-number issue in a second disposable repository, if authorized | Reported as foreign; not treated as a local dependency/sub-issue |
| D10-B4b | Relationship response missing repository identity and stable ID | Reported unverified; no incorrect success |
| D10-B4c | Cross-repository dependency/sub-issue attempt | Refused or rejected; local relationships unchanged |
| D10-B5a | Unknown create reconciliation with a real search result | Repository, title, body, author, creation time, total_count, and incomplete_results checked |
| D10-B5b | Search result truncated or incomplete | `unknown`; no second create |
| D10-B6a | Definite failure in an early step | Later steps not attempted; `not_attempted` reported |
| D10-B6b | Unknown early step, post-read unresolved | Later steps not attempted; `unknown` |
| D10-B6c | Unknown early step, post-read confirms applied | Durable step verified; later steps not attempted; `partial_success` |
| D10-B7 | `--status Done` followed by review/validation facts | Tracker state changed; no engineering-acceptance claim |
| D10-B8a | Native lifecycle + risk labels mode | Preview/ensure creates only risk labels |
| D10-B8b | Labels lifecycle + native fields mode | Preview/ensure creates only lifecycle labels |
| D10-B9a | Existing label same name, color-only difference | Preserved; warning; setup may continue |
| D10-B9b | Existing label semantic description conflict | `CONFLICT` without acceptance; no writes |
| D10-B9c | Semantic conflict plus `--accept-existing-definitions` | Existing definition preserved; explicit acceptance recorded |
| D10-B10a | Existing body with `## Current snapshot (date)` | Dated section replaced and normalized; unrelated sections preserved |
| D10-B10b | Two snapshot candidates or a fenced pseudo-heading | Multiple refused; fenced heading ignored; no silent guess |
| D10-B10c | No snapshot heading | `POLICY_REFUSED`; no automatic append |

D10-B4a requires a second disposable private repository. It runs only if the
human authorizes that second repository; otherwise the row is recorded as
unexecuted and the foreign-identity behavior remains covered by local fixtures.


## 5.7 API details intentionally left to D10

The local implementation follows the official REST documentation but does not
prove live endpoint behavior. D10 must record the actual result for:

- `POST /issues/{n}/issue-field-values` when the target single-select field
  already has a value: update, reject, or duplicate behavior. The tool does not
  fall back to destructive `PUT`.
- The exact response fields for dependencies and sub-issues: issue `id`,
  `repository_url`/`repository`, and pagination completeness.
- Whether `repository.permissions` is present for each credential type and
  target (classic PAT, fine-grained PAT, App user token, Actions token).
- The permission requirement for sub-issue/dependency writes versus status,
  type, labels, and field writes.
- Search `total_count`, `incomplete_results`, and indexing delay for a
  just-created issue.
- Native status `Duplicate` and `Not planned` close/reopen behavior with the
  reference field.
- Whether create/update silently drops type, labels, assignees, status, or
  fields under a lower-permission credential.

A local mock result is not evidence for any of these points.

## 6. Evidence capture

For every matrix row, capture:

- command (without credentials);
- exit code;
- sanitized JSON result;
- issue/label identifiers;
- post-write read used for verification;
- tool revision (full SHA);
- UTC timestamp;
- actor and credential method;
- capability/permission evidence.

Evidence location: `docs/evidence/d10-<run-id>/`. Do not commit tokens, private
logs, or personal environment paths.

## 7. Cleanup

Preferred cleanup deletes the disposable repository (and the optional
foreign-identity repository) created for this run:

1. Capture and sanitize evidence.
2. Confirm the repository full name and ID match the D10 run record.
3. Delete only the D10 repositories, with explicit cleanup authorization.
4. Verify the repository is no longer accessible/listed.
5. Record the deletion result.

If repository deletion is unavailable:

- close all test issues (GitHub issue deletion is not generally available through the API);
- delete only labels created by this run, after confirming they are not shared;
- leave the repository private, record it as retained test data, and request an
  approved cleanup path.

Never delete or modify any repository, issue, label, field, or project not
created by D10.

## 8. Abort conditions

Stop immediately and report without attempting recovery writes when:

- the target repository is not the disposable D10 repository;
- the configured repository ID does not match;
- a credential with broader access than intended is detected;
- an unexpected write is about to target another repository;
- a create result is unknown and unique reconciliation fails;
- cleanup would touch a shared resource;
- the platform returns an undocumented behavior that could affect authority,
  permissions, or identity.

## 9. Exit criteria

D10 passes only when:

- every executed row has actual output and a post-write read;
- refusals performed no write;
- no write touched a non-D10 repository;
- no secret appeared in evidence;
- cleanup is confirmed or explicitly deferred;
- failures are reported as failures, not omitted;
- unexecuted rows are labeled unexecuted.

Passing D10 does not merge PR #8, authorize installation, or claim full
A01–A28 acceptance.
