# Fixture merge authorization mapping

This record distinguishes the human's conditional fixture merge authorization
from ordinary task-level authorization. It does not create or imply human
approval beyond what the user actually wrote.

## Authorization as given

The Issue #6 directive authorizes fixture operations only for explicitly
planned test tasks. Its merge authorization covers **Lightweight/Standard test
PRs** and is conditioned on:

1. the actual planned target PR;
2. the exact final HEAD;
3. independent review bound to that HEAD;
4. actual verification/CI evidence;
5. a merge fact verified after merge.

It explicitly excludes High-risk merges. It does not make merge part of general
task authorization, and it is not a release authorization.

No separate human approval record was invented. The High-risk Issue #3 remains
blocked at the human approval gate.

## Actual merges

| Task | PR | Reviewed/final HEAD | Review | CI at HEAD | Merge commit | Issue result |
|---|---|---|---|---|---|---|
| Feature #1 | #6 | `af132866b6e8f425ca4c479d6e77bd9582ea90d3` | independent fresh-context PASS | both `test` checks success | `7bf8f1ab724585f2e5d8ddc6de60b9f631dd2daf` | #1 closed `completed` / Done |
| Bug #2 | #7 | `f520317935470c8d8a2c24fbd1d6fb1c8269e9e3` | independent fresh-context PASS after main reconciliation | both `test` checks success | `bf35384e80447f6d89291fc6f44bf7026a0cf4b1` | #2 closed `completed` / Done |
| Supplemental Feature #8 | #9 | `243b25364864c4535ee33ca79a38b12e36afbbfd` | independent review READY at exact HEAD | push and PR `test` checks success | `9ff2f8cb91c2731d05c74011b81cd381b649bc9f` | #8 closed `completed` / Done |
| Supplemental Bug #10 | #12 | `8ec57f6e30f5b1f64e7e7ff13fbd50e0f08c0e6b` | independent fresh-context PASS at exact HEAD | push and PR `test` checks success | `adcda5b6e22bb03e5f9c7586b6b85f941482a421` | #10 closed `completed` / Done |
| Fresh-agent Standard #11 | #13 | `92da0b1e46d993a42cfc8bdc53dd90ca3be9fe18` | independent PASS at exact HEAD (RED reconstructed; dispositions recorded) | push and PR `test` checks success | `5b06870ab53226ab980a3ef7f07d6ba4bcb2e239` | #11 closed `completed` / Done |

## Gate behavior actually observed

- Bug #7's first reviewed HEAD `e137763...` was not merged; main advanced, the
  review was invalidated, and a new HEAD `f520317...` was reviewed and merged.
  Stale review/CI was not treated as current.
- PR #9 was created as Draft and marked Ready only after the exact-HEAD review
  and CI gates held.
- PR #12 was created as Draft, checked against the reviewed SHA and CI, then
  marked Ready and merged.
- The High-risk Issue #3 branch has no PR and no merge; its design review
  returned approval-BLOCK and the human approval gate remains pending.

## Review evidence retention

Retained review records:

- PR #6: Issue #1 review comment at 08:22:00Z, before the 08:22:38Z merge.
- PR #13: Issue #11 review/disposition comment at 11:07:14Z, before the
  11:09:13Z merge.

For PRs #7, #9 and #12 an independent-context review was reported in the
execution session, but no reviewer-authored GitHub review/comment or transcript
is retained. Those review claims are **self-attested with independence
unverified**. CI, exact HEAD, merge commit and Issue close are still independently
verifiable. This limitation is why A08 remains partial; see
`review-records.md`.

## Limitation

The fixture has no branch protection or required-check configuration. CI green
is observed check-run success, not enforced required checks. Independent review
was supplied by a separate reviewer context, not by a native GitHub approving
review; the CLI correctly reports `reviewer_independence: unverified` and does
not treat the workflow verdict as native approval.
