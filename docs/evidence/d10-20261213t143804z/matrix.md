# D10 execution matrix — 2026-12-13T14:38:04Z

Run ID: `d10-20261213t143804z`  
D10 execution implementation SHA: `a71bd05db419d25dd6443f75b2776be2dcc91009`
K1/K3/K4 final code SHA: `3db54360d081ce21d55b60160c61151ac530ffe8` (K1 regression re-executed locally; D10 rows were not re-executed at this SHA)  
Initial D10 implementation SHA: `2c79448d359dabc6048280c85d85d38f4caeda0a`
Type-shape fix SHA: `e854cc8be87cd32d9604071237f31b345a5b5178`  
D10 capture local test count: 251 tests, `OK`. Final post-K1 local suite: 252 tests, `OK`.

Status vocabulary: `passed`, `partial`, `failed`, `blocked`, `unsupported`,
`unexecuted`.

The 67 records below are **matrix records, not 67 independent test cases**.
`D10-B6a/B6b/B6c` share one record row; some rows combine setup, write, and
read-back checks.

No test used `ioldyao/devflow-sop` or another business repository as a write
fixture. All writes targeted the two disposable private repositories below.

## Test repositories

| Role | Full name | ID | Node ID | Private | Result |
|---|---|---|---|---|---|
| Main | `ioldyao/devflow-d10-20261213t143804z` | `1495130201` | `R_kgDOWR3gWQ` | true | retained private; deletion blocked by missing `delete_repo` scope |
| Foreign identity | `ioldyao/devflow-d10-foreign-20261213t143804z` | `1495141944` | `R_kgDOWR4OOA` | true | retained private; deletion blocked by missing `delete_repo` scope |

Permissions on both: `admin=true`, `maintain=true`, `push=true`, `triage=true`,
`pull=true`. Credential: existing OAuth `gho_…` account `ioldyao`; scopes
`admin:public_key`, `gist`, `read:org`, `repo`. No scope was added or expanded.

## Refusals and conflict controls

| ID | Result | Evidence |
|---|---|---|
| D10-R1 write without `--authorize` | passed — `POLICY_REFUSED` | `refuse-no-authorize.json` |
| D10-R2 write with `--no-policy` | passed — `POLICY_REFUSED` | `refuse-no-policy.json` |
| D10-R3 target identity mismatch | passed — `IDENTITY_MISMATCH` | `refuse-identity-mismatch.json` |
| D10-R4 read-only/triage-only credential | unexecuted — no such credential; permissions not expanded | — |
| D10-R5 status not in native catalog | passed — `POLICY_REFUSED` | `refuse-invalid-status.json` |
| D10-R6 native risk field missing | passed — `CAPABILITY_MISSING` | `create-risk-field-blocked.json`, `refuse-native-field-missing-update.json` |
| D10-R7 Duplicate without reference | passed — `POLICY_REFUSED` | `refuse-duplicate-without-reference.json` |
| D10-R8 direct lifecycle-label edit | passed — `POLICY_REFUSED` | `refuse-direct-lifecycle-label.json` |
| D10-R9 stale `updated_at` | passed — `CONFLICT` | `refuse-stale-updated.json` |
| D10-R10 stale body SHA-256 | passed — `STALE_SNAPSHOT` | `refuse-stale-body.json` |

After refusals, issue #4 retained its original title/body/timestamp:
`issue-4-after-refusals.json`.

## Label setup

| ID | Result | Evidence |
|---|---|---|
| D10-L1 preview on empty repo | passed — 10 missing, no writes | `labels-preview.json` |
| D10-L2 ensure with authorization | passed — 10 created and read back | `labels-ensure-1.json`, `labels-after-ensure.json` |
| D10-L3 ensure rerun | passed — 10 preserved, no duplicates | `labels-ensure-2.json` |
| D10-L4 existing definition preserved | passed for semantic conflict; color-only covered locally | `labels-preview-conflict.json`, `labels-ensure-conflict-refused.json`, `labels-ensure-conflict-accepted.json`, `label-conflict-after.json` |

## Create

| ID | Result | Evidence |
|---|---|---|
| D10-C1 minimal create | passed — issue #1/#2 created and read back | `create-native.json`, `create-native-v2.json` |
| D10-C2 native create with type/status/owner | passed at `e854cc8`. Initial run at `2c79448` was `partial_success`: live `type` is top-level, fixtures used `issue_type`; fixed in `e854cc8`, rerun confirmed | `create-native.json` (pre-fix), `create-native-v2.json` (post-fix) |
| D10-C3 Compatible create with status/risk labels | passed — exactly one lifecycle and one risk label | `create-compatible.json` |
| D10-C4 create with parent | passed — parent sub-issue read back | `create-with-parent.json`, `parent-sub-issues-after-create.json` |
| D10-C5 known duplicate candidate without acknowledgement | passed — `POLICY_REFUSED`, no create | `refuse-duplicate-candidate.json` |
| D10-C6 known duplicate candidate with acknowledgement | passed — one issue created | `create-duplicate-ack.json` |
| D10-C7 terminal initial status | passed — `POLICY_REFUSED` | `refuse-terminal-create.json` |
| D10-C8 unavailable type | passed — `UNSUPPORTED` | `refuse-unavailable-type.json` |
| D10-C9 unknown create reconciliation | unexecuted — no deliberate network loss; covered by local fault injection | — |

## Update and lifecycle

| ID | Result | Evidence |
|---|---|---|
| D10-U1 title update | passed | `update-title.json` |
| D10-U2 snapshot-only update | passed — dated heading normalized; decision log preserved | `update-in-progress.json`, `body-after-snapshot.md` |
| D10-U3 native status sequence | passed — Todo/In progress/In review/Done | `update-in-progress.json`, `update-in-review.json`, `update-done.json` |
| D10-U4 reopen | passed — Done -> Todo reopened | `update-reopen-todo.json` |
| D10-U5 Not planned | passed — closed, not-planned reason | `update-not-planned.json` |
| D10-U6 Duplicate | passed with `already_satisfied` semantics — the original real transition closed the issue; the final-revision rerun PATCH returned HTTP 422 because it was already Duplicate, and post-read plus GraphQL `duplicateOf` verified the target. The final PATCH is not claimed as a new success. See `k1-duplicate-semantics.md` | `update-duplicate.json`, `update-duplicate-verified.json`, `issue-2-duplicate-verified.json`, `k1-duplicate-semantics.md` |
| D10-U7 Compatible sequence and reopen | passed | `update-compatible-in-progress.json`, `update-compatible-done.json`, `update-compatible-reopen.json`, `issue-6-after-compatible.json` |
| D10-U8 native type | passed — Task -> Bug | `update-type-bug.json` |
| D10-U9 native risk field | blocked — no account-level Risk field; creating one is out of scope | `create-risk-field-blocked.json`, `refuse-native-field-missing-update.json` |
| D10-U10 risk labels | passed — standard -> high, exactly one label | `update-risk-label-standard.json`, `update-risk-label-high.json` |
| D10-U11 label add/remove | passed | `update-label-add.json`, `update-label-remove.json` |
| D10-U12 owner/takeover | partial — self/no-owner paths passed; other-account and multi-assignee paths unexecuted (no second test account) | `create-native-v2.json`, `update-title.json` |
| D10-U13 dependencies | passed — add/remove read back with repo+number+ID | `update-deps-subs-add.json`, `update-deps-subs-remove.json`, `deps-present.json` |
| D10-U14 sub-issues | passed — add/remove read back | `update-deps-subs-add.json`, `update-deps-subs-remove.json`, `subs-present.json` |
| D10-U15 partial status+label failure | unexecuted — local fault injection | — |
| D10-U16 concurrent edit | unexecuted — local fault injection | — |

## Safety and B1–B10 additions

| ID | Result | Evidence |
|---|---|---|
| D10-S1 secret leakage | passed — scan found no token/auth header/private key | evidence directory scan |
| D10-S2 labels/fields preservation | partial — labels passed; native fields blocked | `update-label-*`, `label-conflict-after.json`, field evidence |
| D10-S3 repository rename | unexecuted | — |
| D10-S4 write path scope | passed — code review plus all outputs target the D10 repos | — |
| D10-B1a classic scope without target permissions | unexecuted — credential has repository permissions | — |
| D10-B1b `repository.permissions.push` | passed — admin/push/triage present and evidence recorded | `identity-native.json`, create/update outputs |
| D10-B1c triage-only writes | unexecuted — no triage-only credential | — |
| D10-B2a other-actor owner conflict | unexecuted — no second account | — |
| D10-B2b multi-assignee takeover | unexecuted — no second account | — |
| D10-B2c snapshot on another owner's issue | unexecuted — no second account | — |
| D10-B3a paginated field read | blocked — no issue fields; no account-level changes | `capabilities.json` |
| D10-B3b unsupported field shape | unexecuted — no fields to read | — |
| D10-B3c POST existing single-select | blocked — no issue fields | — |
| D10-B4a foreign same-number relationship | passed — foreign #1 remained; local #1 added/removed and verified by stable ID | `blocked-by-with-foreign.json`, `update-foreign-same-number-add.json`, `update-foreign-same-number-remove.json`, `blocked-by-final.json` |
| D10-B4b missing relationship identity | unexecuted — API returned `id`/`repository_url` | `deps-present.json`, `subs-present.json` |
| D10-B4c cross-repository dependency attempt | partial — GitHub accepted an external cross-repo dependency created as a setup fixture; the tool correctly reported/preserved the foreign relation and added/removed the local same-number relation. The planned "tool refuses a cross-repo write" scenario was not exercised because Slice B exposes no cross-repo write | `foreign-dependency-create.json`, `update-foreign-same-number-add.json`, `update-foreign-same-number-remove.json` |
| D10-B5a unknown create attribution | unexecuted — no deliberate network loss | — |
| D10-B5b truncated search | unexecuted — local fault injection | — |
| D10-B6a/B6b/B6c stop conditions | unexecuted — local fault injection | — |
| D10-B7 Done is tracker-only | passed — warning emitted; no engineering-acceptance claim | `update-done.json` |
| D10-B8a native lifecycle + risk labels | passed — risk labels only | `update-risk-label-*` |
| D10-B8b labels lifecycle + native fields | unexecuted | — |
| D10-B9a color-only label difference | unexecuted live; local regression passes | — |
| D10-B9b semantic label conflict | passed — `CONFLICT`, no writes | `labels-ensure-conflict-refused.json` |
| D10-B9c explicit acceptance | passed — existing definition preserved | `labels-ensure-conflict-accepted.json`, `label-conflict-after.json` |
| D10-B10a dated snapshot heading | passed | `update-in-progress.json`, `body-after-snapshot.md` |
| D10-B10b multiple/fenced headings | passed — multiple refused; fenced pseudo-heading ignored | `refuse-snapshot-multiple.json`, `issue-8-body-after-refusal.md`, `update-fenced-snapshot.json`, `issue-10-body-after-snapshot.md` |
| D10-B10c missing snapshot heading | passed — `POLICY_REFUSED` | `refuse-snapshot-missing.json` |

## Real API differences from mocks

1. **Issue type shape:** live REST issue payload uses top-level `type`, not
   `issue_type`. Initial create was reported partial; fixed in `e854cc8` and
   rerun successfully. Regression test added.
2. **Cross-repository dependencies:** GitHub accepted a dependency from the
   main test repo to issue #1 of the foreign repo. The tool read the foreign
   relationship with repository identity and did not confuse it with the local
   issue #1.
3. **Relationship payload:** live responses include `id`, `repository_url`, and
   a `repository` object, matching the identity-aware parser.
4. **Repository permissions:** `repository.permissions` exposed
   `admin/maintain/push/triage/pull` for this credential.
5. **Issue fields:** the test account has no issue-field definitions; native
   field writes were blocked rather than modifying account-level settings.
6. **Duplicate reference:** the REST issue payload does not expose the
   duplicate reference, but GraphQL `Issue.duplicateOf` does. The tool now reads
   and verifies that reference instead of claiming success from status alone.
7. **Compatible mode:** native status remains `Backlog` while lifecycle labels
   represent the configured authority; this is expected and was not mistaken
   for native status.
8. **Visibility casing:** repository payload returns `PRIVATE`; no behavior
   depended on casing.

## Cleanup

- Deletion was attempted for both repositories and failed with HTTP 403:
  the existing OAuth token lacks `delete_repo`.
- Per the approved fallback, all 10 main test issues and the foreign test issue
  were closed; the 10 `devflow:*` labels created by this run were deleted.
- Both repositories remain **private** and retained:
  - `ioldyao/devflow-d10-20261213t143804z` (`1495130201`)
  - `ioldyao/devflow-d10-foreign-20261213t143804z` (`1495141944`)
- Final retained state: all 10 main issues and the foreign issue are CLOSED;
  only the 10 default GitHub labels remain (`cleanup-issues-final.json`,
  `cleanup-foreign-issues-final.json`, `labels-final.json`).
- No other repository, global setting, collaborator, permission, Issue Field,
  Issue Type, Project, or secret was modified.

## Overall statistics

- Passed: 44
- Partial: 3
- Blocked: 3
- Unexecuted: 17
- Failed: 0
- Unsupported: 0
- Total matrix records: 67 (not 67 independent test cases)

The blocked/unexecuted rows are explicitly not counted as passed. No API
failure was converted into a pass.
