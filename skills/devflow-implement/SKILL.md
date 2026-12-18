---
name: devflow-implement
description: Use when investigating a bug read-only, or implementing/fixing/refactoring/continuing work from an approved devflow plan or change note. Investigation authorization is not fix authorization. Not for design-only, independent review, merge, or release.
license: MIT
compatibility: Requires the devflow-sop native Skills and the sibling skills/_shared references; no third-party skill pack.
metadata:
  devflow_stage: implement
  devflow_contract: "v1"
  devflow_version: "0.4"
---

# devflow-implement

## Purpose

Two modes:

- **Investigate/diagnose:** read-only reproduction, logs, code inspection,
  isolated diagnostics, and root-cause evidence before a fix design exists.
- **Implement:** execute a risk-appropriate approved change note, short plan,
  or spec-plan (or design) with TDD or verification-first development,
  debugging, refactoring, and evidence.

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
- Standard/High-risk implementation with no risk-appropriate approved
  contract. Investigation mode is still allowed.

## Preconditions

**Investigate mode:**

- explicit authorization to investigate the target repository/issue;
- read-only scope: no production-code edits, no fix, no merge;
- reproduction/log/environment access and a safe isolation boundary;
- the symptom and expected behavior are stated.

**Implement mode:**

- a risk-appropriate approved contract: Lightweight has an explicit change
  note; Standard has an approved change note, short plan, or spec-plan as risk
  requires; High-risk has an approved design plus the necessary plan,
  risk/security notes, and rollback. For a bug, diagnosis/root-cause evidence
  and the approved fix contract;
- exact issue/branch/base and execution owner;
- test/verification commands identified;
- no unresolved design decision;
- explicit code/test authorization. Commit and push are included only when the
  authorization covers them; a PR/Draft PR/Ready PR needs its own authorization.
  One instruction may bundle several operations and stages; do not re-confirm
  an already authorized checkpoint.

Read:
- [stage ownership](../_shared/references/stage-ownership.md)
- [delivery selection](../_shared/references/delivery-selection.md)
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
   implement minimal code, watch GREEN, run affected checks, and commit selected
   paths only when commit authorization covers it. Code-change authorization
   alone does not authorize commit, push, or a PR.
4. **Debug by root cause.** Reproduce, isolate, form one hypothesis, test it,
   fix the cause, add regression proof. After repeated failed fixes, stop and
   question the design.
5. **Handle deviations.** Plan-only deviations are recorded; spec/design
   changes stop for approval. A suspected High-risk boundary stops sensitive
   modifications and requires reclassification.
6. **Self-review.** Check scope, dead code, error handling, tests, docs, and
   evidence. Do not call this independent review.
7. **Persist stage progress with Checkpoint/Handoff.** At a meaningful
   milestone, pause, or partial implementation, persist through the existing
   `devflow-checkpoint-resume` mechanism when commit/push authorization covers
   it. Record actual tests, incomplete or pending review state, blockers, and
   remaining work; do not claim merge readiness or completion. A partial
   checkpoint does not create a PR or imply full CI. Before any remote branch
   push — including an ordinary task branch with no PR — identify and report
   host CI trigger policy/resource impact from project rules/docs and read-only
   CI configuration; never edit host CI.
8. **Explicit early-collaboration PR creation only.** Use `devflow-deliver` to
   create a PR only when the user explicitly requests early collaboration or
   states integration-delivery intent, and PR authorization covers it. Updating
   an existing PR or pushing a PR branch requires the authorization for that
   operation plus the CI-impact report, not a fresh integration-intent
   decision. Do not create a PR merely because implementation reached a
   milestone or stage boundary. Before any CI-triggering PR action or PR-branch
   push, identify and report host CI trigger policy/resource impact; a Draft PR
   is not merge-ready or automatically CI-free.
9. **Prepare handoff.** List changed paths, commits, commands/results,
   deviations, incomplete work, and `Next: devflow-review` or the named next
   stage; stage completion does not authorize delivery or merge.

## Outputs

- Investigation: reproduction, logs, root cause, rejected alternatives, risk
  re-evaluation, recommended change note/spec/plan; no production fix.
- Implementation: code/tests, branch, commit SHAs, changed paths, RED/GREEN and
  validation evidence, deviations, remaining work/blockers, and checkpoint or
  handoff state when authorized (not a delivery claim).
- `Next: devflow-design-plan` after investigation unless a Lightweight change
  note is already approved; `Next: devflow-review` at the exact HEAD, or
  `Next: devflow-checkpoint-resume`/the named next stage for a paused or
  partial checkpoint.

## Stop conditions and authorization

- Investigation would require a production-code change or sensitive action.
- No risk-appropriate approved contract for Standard/High-risk implementation
  (Lightweight needs an explicit change note).
- Scope/risk escalation or suspected High-risk boundary.
- Missing primitive that belongs in an earlier change.
- Test failure caused by the environment rather than the change, when it
  prevents a reliable result.
- Unrelated dirty worktree, wrong branch/base, or ownership conflict.
- A destructive command, merge, release, or deploy would be needed.
- Commit, push, or PR is requested without the corresponding authorization.
- A remote push or CI-triggering PR action lacks CI-policy/resource-impact
  awareness, or would require editing host CI configuration or uncovered
  authorization. A branch with no PR is not exempt from host CI policy.
- The plan is broken in a way that requires a design decision.

Code/test authorization does not include commit, push, PR, merge, release,
deploy, or destructive environment operations. A bundled instruction may cover
several of them; a narrow code authorization does not expand by convenience.
Tracker snapshot/lifecycle/close writes are not performed here: route the
proposed write through `devflow-task` and the Issue #2 deterministic write
contract. Do not use an arbitrary `gh issue edit`/`gh issue close`.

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
- Implementation → `devflow-review` at the exact HEAD. A completed stage is
  persisted through checkpoint/handoff when authorized, not automatically
  delivered as a PR or full CI.
- The same Agent may continue only within the current authorization; stop if
  the next stage needs a new authorization, independent context, or approval.

## Progress update

At an investigation milestone or implementation checkpoint, update the Issue
snapshot when authorized: stage, review context, commit/SHA, completed/
remaining, verification, blockers, next action. State incomplete/unverified
items honestly; stage progress does not imply task completion or a PR. Route
the write through `devflow-task`; do not use an ad-hoc `gh issue edit`/`gh issue
close`. Do not write on every command.

## References

- Canonical shared: [stage ownership](../_shared/references/stage-ownership.md),
  [delivery selection](../_shared/references/delivery-selection.md),
  [risk](../_shared/references/risk-matrix.md),
  [authorization](../_shared/references/authorization-matrix.md),
  [evidence](../_shared/references/evidence-contract.md),
  [progress](../_shared/references/progress-maintenance.md),
  [spec](../_shared/references/spec-contract.md).
- Local: [investigation](references/investigation.md),
  [TDD and debugging](references/tdd-and-debugging.md),
  [plan execution](references/plan-execution.md).

## Tool invocation

See [the shared invocation contract](../_shared/references/tool-invocation.md). In an installed project use `python3 .devflow/bin/devflow.py`; in the canonical devflow-sop source checkout use `python3 -m devflow` with the same arguments.
