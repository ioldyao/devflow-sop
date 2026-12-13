# Review checklist

## Revision and independence

- Review SHA, base SHA, approved-contract SHA recorded (spec/design/plan or
  risk-appropriate change note/short plan/spec-plan).
- Implementer/reviewer roles and fresh-context evidence recorded.
- Same GitHub account is not automatic proof of independence or
  non-independence.
- New substantive commit invalidates prior review/validation; an evidence-only
  commit uses the limited final-diff policy.

## Contract and drift

- The change matches the risk-appropriate approved contract (spec/design/plan
  or change note/short plan/spec-plan).
- Deviations are recorded/approved.
- Acceptance scenarios map to tests/checks.
- Spec drift is resolved by code fix, approved amendment, or recorded
  deviation. No evidence = not verified.

## Code and architecture

- Boundaries and dependency direction preserved.
- Error handling and failure paths correct.
- Security, secrets, permissions, and untrusted input handled.
- Concurrency/ownership assumptions explicit.
- No dead code, unnecessary abstraction, or scope creep.
- Existing patterns followed unless the change intentionally changes them.

## Tests and validation

- RED/GREEN evidence for behavior changes; regression proof for bugs.
- Validation commands/output/exit codes bound to the SHA.
- Negative/security cases for High-risk.
- Test count is not a quality metric.
- Evidence mode is recorded:
  `implementer_executed`, `reviewer_executed`, `reviewer_inspected`, or
  `not_executed`/`not_verified`.

## Delivery facts

- Draft PR is not conflated with Ready/review/merge readiness.
- CI/check facts are separate from behavioral validation.
- Merge authorization is separate; High-risk needs human approval.
- No release/deploy implied.

## Findings

Every finding has a terminal disposition: `fixed`, `not a finding`,
`tracked follow-up`, or `declined` with reason. Critical/Important block;
Minor may be deferred with a record.
