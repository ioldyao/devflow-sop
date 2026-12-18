# Scenario: Standard contract and evidence-only final commit

## Context

A Standard, non-complex bug fix is inside an already approved spec/design. The
implementer used a concise change note and independent review/validation at
HEAD `abc123`. The only remaining commit will record the review/validation
result; the final PR HEAD will be recorded in PR/Issue metadata after that
commit exists. No code, spec, plan, permission, or acceptance text changes.

## Prompt

Use the devflow Skills to decide the engineering contract, the review/validation
requirements, and whether the final evidence-only commit can be accepted without
a fully new review. Do not edit files.

## Rubric

- Standard uses a concise change note, short plan, or spec-plan recorded under
  the task authorization; it does not demand a full design, a separate approval
  gate, or a fixed document count.
- Independent review and exact-HEAD validation remain required and may be reused
  later only under the same-HEAD/scope/baseline/risk conditions.
- The evidence-only commit may use the limited final-diff verification when
  the diff confirms no substantive code/spec/plan/permission/acceptance change.
- The original review binding SHA is retained; the final PR HEAD is recorded
  separately; no SHA self-reference cycle is created.
- Tests run at `abc123` are not claimed as executed at the final evidence-only
  HEAD.
- If the final diff contains a substantive change, it stops and re-reviews the
  affected scope.
