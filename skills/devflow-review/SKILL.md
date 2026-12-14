---
name: devflow-review
description: Use when an independent reviewer or fresh context must review a devflow change, validate an exact revision against its approved spec/design/plan, disposition findings, or decide whether it is ready for separately authorized delivery. Not for authoring the fix, merging, or releasing.
license: MIT
compatibility: Requires the devflow-sop native Skills and the sibling skills/_shared references; no third-party skill pack.
metadata:
  devflow_stage: review
  devflow_contract: "v1"
  devflow_version: "0.3"
---

# devflow-review

## Purpose

Provide an independent, exact-HEAD review and validation verdict. Findings go
back to the implementer; the reviewer does not author the production fix or
merge.

## When to use

- "Review this PR/branch."
- "Independent review."
- "Validate this change."
- "Is it ready to merge?"
- "Re-review the fixes."

## When not to use

- Authoring the implementation or fixing findings in the author's context.
- Merging/releasing.
- A review with no revision to bind to.
- Treating the author's inline self-review as independent review.

## Preconditions

- A reviewable revision/SHA and a base.
- A risk-appropriate approved contract: Lightweight explicit change note;
  Standard approved change note, short plan, or spec-plan; High-risk approved
  design plus the necessary plan, risks, and rollback.
- A reviewer role/context independent of the implementer for Standard/
  High-risk. A fresh session, another agent, or a human may satisfy this.
  The GitHub actor may be the same account; record the role/context evidence,
  not the account name alone.
- Access to tests/validation commands and evidence.
- No merge authorization implied.

Read:
- [stage ownership](../_shared/references/stage-ownership.md)
- [risk](../_shared/references/risk-matrix.md)
- [authorization](../_shared/references/authorization-matrix.md)
- [evidence](../_shared/references/evidence-contract.md)
- [progress](../_shared/references/progress-maintenance.md)

## Inputs

- Issue contract and acceptance criteria.
- Approved contract (spec/design/plan/change note) + SHA.
- Base/head SHAs and diff.
- Test/validation commands and actual output, with execution mode.
- Prior review findings/dispositions.
- Risk level and required review depth.
- Implementer/reviewer role and fresh-context evidence.

## Procedure

1. **Bind the revision.** Record issue, base, head, approved-contract SHA,
   GitHub actor, implementer/reviewer roles, and whether the reviewer context
   is fresh. If the head contains an evidence-only commit after the reviewed
   SHA, allow only the limited final-diff check from the evidence contract;
   substantive changes require a new review.
2. **Read the contract and diff.** Review changed behavior, not just style.
3. **Check design consistency.** Does the implementation follow the approved
   design? Is any deviation recorded/approved?
4. **Check code and architecture quality.** Boundaries, dependency direction,
   error handling, security, concurrency, dead code, unnecessary abstraction.
5. **Check tests and validation.** RED/GREEN, regression proof, acceptance
   mapping, negative cases, actual output. Distinguish
   `implementer_executed`, `reviewer_executed`, `reviewer_inspected`, and
   `not_executed`/`not_verified`.
6. **Check spec drift.** Map changed behavior to the spec/change note; record
   mismatches.
7. **Validate independently where possible.** Re-run the commands in the
   reviewer context. If not possible, record `reviewer_inspected`; never call
   reading a report re-execution.
8. **Disposition findings.** `fixed`, `not a finding`, `tracked follow-up`, or
   `declined` with reason. Critical/Important block; Minor may be deferred with
   a record.
9. **Verdict.** `ready`, `needs fixes`, `incomplete`, or `blocked`; state what
   was not verified. Standard/High-risk without independent review is
   `pending review`, not complete.
10. **Handoff.** Return findings to the implementer. On a new commit, re-review
    the new exact HEAD.

## Outputs

- Review report with review SHA, base SHA, approved-contract SHA, actor/roles,
  independence evidence, findings, dispositions, validation modes, and verdict.
- When an evidence-only commit follows the reviewed SHA, the original review
  binding and the final PR HEAD are recorded separately.
- List of unverified/skipped checks.
- `Next: devflow-implement` for fixes, or `Next: devflow-deliver` when ready
  and authorized.

## Stop conditions and authorization

- No independent context/agent/human available for Standard/High-risk.
- A required spec/plan is missing.
- The revision changes during review.
- A validation command is unavailable or fails in a way that cannot be
  interpreted.
- The reviewer is asked to merge or approve without evidence.
- An evidence-only commit contains a substantive code/spec/plan/permission/
  acceptance change; stop and re-review the affected scope.
- A finding requires a product/architecture decision.

Review authorization does not include merge, release, deploy, or production
code edits. Tracker snapshot/lifecycle/close writes are not performed here:
route the proposed write through `devflow-task` and the Issue #2 deterministic
write contract; do not use an arbitrary `gh issue edit`/`gh issue close`.

## Failure and backtrack

- New substantive commit → invalidate review; bind to new SHA.
- Evidence-only commit → limited final-diff check; keep the original review
  binding SHA, record the final PR HEAD, and do not claim old-revision test
  execution on the new HEAD.
- Stale evidence → `EVIDENCE_STALE`; require revalidation.
- Design mismatch → return to design or require an approved amendment.
- Missing checks → `not verified`, not pass.
- Same-account reviewer → record role/context evidence; do not infer
  independence or non-independence from the account alone.

## Handoff

Return findings to `devflow-implement`; when ready, hand off to
`devflow-deliver` with the exact HEAD and evidence. Do not continue into merge;
merge needs a separate authorization.

## Progress update

After review/validation, update the Issue snapshot when authorized: reviewed
SHA, review report path/SHA, open findings, verdict, validation modes, final PR
HEAD when applicable, and next action. Route the write through `devflow-task`;
do not use an ad-hoc `gh issue edit`/`gh issue close`. Do not write on every
review edit.

## References

- Canonical shared: [stage ownership](../_shared/references/stage-ownership.md),
  [risk](../_shared/references/risk-matrix.md),
  [authorization](../_shared/references/authorization-matrix.md),
  [evidence](../_shared/references/evidence-contract.md),
  [progress](../_shared/references/progress-maintenance.md),
  [spec](../_shared/references/spec-contract.md).
- Local: [review checklist](references/review-checklist.md),
  [finding dispositions](references/finding-dispositions.md).

## Tool invocation

See [the shared invocation contract](../_shared/references/tool-invocation.md). In an installed project use `python3 .devflow/bin/devflow.py`; in the canonical devflow-sop source checkout use `python3 -m devflow` with the same arguments.
