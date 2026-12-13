---
name: devflow-implement
description: Use when investigating a bug read-only, or implementing/fixing/refactoring/continuing work from an approved devflow plan or change note. Investigation authorization is not fix authorization. Not for design-only, independent review, merge, or release.
license: MIT
compatibility: Requires the devflow-sop native Skills and the sibling skills/_shared references; no third-party skill pack.
metadata:
  devflow_stage: implement
  devflow_contract: "v1"
  devflow_version: "0.3"
---

# devflow-implement

## Purpose

Two modes:

- **Investigate/diagnose:** read-only reproduction, logs, code inspection,
  isolated diagnostics, and root-cause evidence before a fix design exists.
- **Implement:** execute an approved plan/change note with TDD or
  verification-first development, debugging, refactoring, and evidence.

Investigation authorization is not fix authorization.

## When to use

- "Investigate/reproduce this bug and find the root cause."
- "Implement this plan."
- "Fix this bug."
- "Refactor this module."
- "Continue implementation."
- "Use TDD for this change."
- "The review found these issues; fix them."

## When not to use

- Design-only/planning-only requests (use `devflow-design-plan`).
- Independent review/validation (use `devflow-review`).
- Merge/release/deploy (use `devflow-deliver`).
- Standard/High-risk implementation with no approved design/plan/change note.
  Investigation mode is still allowed.

## Preconditions

**Investigate mode:**

- explicit authorization to investigate the target repository/issue;
- read-only scope: no production-code edits, no fix, no merge;
- reproduction/log/environment access and a safe isolation boundary;
- the symptom and expected behavior are stated.

**Implement mode:**

- approved design/plan for Standard/High-risk, or a clear Lightweight change
  note; for a bug, the diagnosis/root-cause evidence and approved fix contract;
- exact issue/branch/base and execution owner;
- test/verification commands identified;
- no unresolved design decision;
- authorization for code/tests/local commits; push/Draft PR only if included.

Read:
- [stage ownership](../_shared/references/stage-ownership.md)
- [risk](../_shared/references/risk-matrix.md)
- [authorization](../_shared/references/authorization-matrix.md)
- [evidence](../_shared/references/evidence-contract.md)
- [progress](../_shared/references/progress-maintenance.md)
- [spec contract](../_shared/references/spec-contract.md)

## Inputs

- Investigation evidence: reproduction, logs, root cause, affected contract.
- Approved design/spec/plan/change note + SHA.
- Current code/tests and repository rules.
- Risk level and review requirements.
- Prior review findings and dispositions.
- Test/validation commands and environment constraints.
- Optional decomposition/dependency/conflict map for large work.

## Procedure

### Investigate mode (read-only)

1. Confirm the investigation authorization and target. Do not modify production
   code.
2. Reproduce consistently; capture commands, output, environment, and failure
   boundary.
3. Trace the data/control flow; form one hypothesis at a time and test it.
4. Record root cause, rejected alternatives, affected behavior, and risk
   re-evaluation.
5. Stop. Produce the diagnosis and recommended artifact. Do not fix.

### Implement mode

1. **Verify the gate.** Confirm the approved artifact/change note, diagnosis
   (for a bug), risk, scope, branch, and owner. If any is missing, stop.
2. **Read the plan and relevant code.** Do not re-read unrelated history.
3. **Work in small tasks.** For each task: write/confirm the test, watch RED,
   implement minimal code, watch GREEN, run affected checks, commit selected
   paths.
4. **Debug by root cause.** Reproduce, isolate, form one hypothesis, test it,
   fix the cause, add regression proof. After repeated failed fixes, stop and
   question the design.
5. **Handle deviations.** Plan-only deviations are recorded; spec/design
   changes stop for approval. A suspected High-risk boundary stops sensitive
   modifications and requires reclassification.
6. **Self-review.** Check scope, dead code, error handling, tests, docs, and
   evidence. Do not call this independent review.
7. **Optional Draft PR.** If authorized, use `devflow-deliver` Draft PR mode to
   expose work/CI. It does not require review completion and is not a merge
   claim.
8. **Prepare handoff.** List changed paths, commits, commands/results,
   deviations, remaining work, and `Next: devflow-review`.

## Outputs

- Investigation: reproduction, logs, root cause, rejected alternatives, risk
  re-evaluation, recommended change note/spec/plan; no production fix.
- Implementation: code/tests, branch, commit SHAs, changed paths, RED/GREEN and
  validation evidence, deviations, remaining work/blockers.
- `Next: devflow-design-plan` after investigation unless a Lightweight change
  note is already approved; or `Next: devflow-review` with the exact HEAD.

## Stop conditions and authorization

- Investigation would require a production-code change or sensitive action.
- No approved design/plan/change note for Standard/High-risk implementation.
- Scope/risk escalation or suspected High-risk boundary.
- Missing primitive that belongs in an earlier change.
- Test failure caused by the environment rather than the change, when it
  prevents a reliable result.
- Unrelated dirty worktree, wrong branch/base, or ownership conflict.
- A destructive command, merge, release, or deploy would be needed.
- The plan is broken in a way that requires a design decision.

Code authorization does not include merge, release, deploy, or destructive
environment operations. Push/Draft PR/Ready PR need the appropriate task
authorization.

## Failure and backtrack

- Cannot reproduce → report the evidence gap; do not design a speculative fix.
- Failing test → debug; do not patch the symptom.
- Plan defect → record a ruling/decision, update the plan if authorized, or
  return to design.
- Spec conflict → stop; amend spec/design with approval.
- Review findings → fix only with a test that reproduces each finding; return
  to review after the new HEAD.

## Handoff

- Investigation → `devflow-design-plan` for the fix artifact, unless a
  Lightweight change note is already approved.
- Implementation → `devflow-review` at the exact HEAD.
- The same Agent may continue only within the current authorization; stop if
  the next stage needs a new authorization, independent context, or approval.

## Progress update

At an investigation milestone or implementation checkpoint, update the Issue
snapshot when authorized: stage, commit/SHA, completed/remaining, verification,
blockers, next action. Do not write on every command.

## References

- Canonical shared: [stage ownership](../_shared/references/stage-ownership.md),
  [risk](../_shared/references/risk-matrix.md),
  [authorization](../_shared/references/authorization-matrix.md),
  [evidence](../_shared/references/evidence-contract.md),
  [progress](../_shared/references/progress-maintenance.md),
  [spec](../_shared/references/spec-contract.md).
- Local: [investigation](references/investigation.md),
  [TDD and debugging](references/tdd-and-debugging.md),
  [plan execution](references/plan-execution.md).
