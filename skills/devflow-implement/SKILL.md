---
name: devflow-implement
description: Use when investigating a bug read-only, or implementing/fixing/refactoring/continuing work from a risk-appropriate devflow plan or change note. Investigation authorization is not fix authorization. Not for design-only, independent review, merge, or release.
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
- **Implement:** execute a risk-appropriate change note, short plan,
  spec-plan, or approved High-risk design with risk-scaled verification,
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
- High-risk implementation with no approved design/plan, or Standard/Lightweight
  implementation outside the explicit task scope. Investigation mode is still
  allowed.

## Preconditions

**Investigate mode:**

- explicit authorization to investigate the target repository/issue;
- read-only scope: no production-code edits, no fix, no merge;
- reproduction/log/environment access and a safe isolation boundary;
- the symptom and expected behavior are stated.

**Implement mode:**

- a risk-appropriate contract: Lightweight has an explicit change note or task
  scope; Standard has a concise change note/short plan recorded under the task
  authorization when nontrivial (no separate design-approval pause for in-scope
  work); High-risk has an approved design plus the necessary plan,
  risk/security notes, and rollback. For a bug, diagnosis/root-cause evidence
  and the fix contract;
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
- Risk-appropriate contract: change note or short plan for Lightweight/Standard,
  approved design/spec/plan + SHA for High-risk.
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

1. **Verify the gate.** Confirm the risk-appropriate contract/change note,
   diagnosis (for a bug), risk, scope, branch, and owner. High-risk requires an
   approved design and required approvals; in-scope Lightweight/Standard work
   proceeds under the explicit task authorization without a separate design
   approval pause. If a required precondition is missing, stop.
2. **Read the plan and relevant code.** Do not re-read unrelated history.
3. **Work in small verifiable steps.** Scale verification to risk:
   - Lightweight: targeted verification; a new test only when behavior needs
     regression proof.
   - Standard: regression/failing test when meaningful plus affected checks;
     do not perform ceremonial RED/GREEN when existing coverage, mechanical
     edits, or project constraints make it low-value.
   - High-risk: reproduction, regression, and required negative/security/
     rollback checks.
   Commit selected paths only when commit authorization covers it. Code-change
   authorization alone does not authorize commit, push, or a PR.
4. **Debug by root cause.** Reproduce, isolate, form one hypothesis, test it,
   fix the cause, add regression proof. After repeated failed fixes, stop and
   question the design.
5. **Handle deviations.** Plan-only deviations are recorded; spec/design
   changes stop for approval. A suspected High-risk boundary stops sensitive
   modifications and requires reclassification.
6. **Self-review.** Check scope, dead code, error handling, tests, docs, and
   evidence. Do not call this independent review.
7. **Persist only when needed.** At a meaningful milestone, pause, or partial
   implementation that needs recovery/handoff, persist through the existing
   `devflow-checkpoint-resume` mechanism when commit/push authorization covers
   it. Ordinary completed tasks do not require a Task Manifest or handoff. For
   any manifest-backed checkpoint, preserve complete recovery fields and keep
   the Issue snapshot synchronized (`ISSUE_DRIFT`). Record actual tests,
   incomplete or pending review state, blockers, and remaining work; do not
   claim merge readiness or completion. A partial checkpoint does not create a
   PR or imply full CI. Before any remote branch push — including an ordinary
   task branch with no PR — apply the CI-impact boundary in
   [delivery selection](../_shared/references/delivery-selection.md); never edit
   host CI.
8. **Explicit early-collaboration PR creation only.** Use `devflow-deliver` to
   create a PR only when the user explicitly requests early collaboration or
   states integration-delivery intent, and PR authorization covers it. Updating
   an existing PR or pushing a PR branch requires the authorization for that
   operation plus the CI-impact report, not a fresh integration-intent
   decision. Do not create a PR merely because implementation reached a
   milestone or stage boundary. Before any CI-triggering PR action or PR-branch
   push, apply the canonical CI-impact rule in
   [delivery selection](../_shared/references/delivery-selection.md); a Draft PR
   is not merge-ready or automatically CI-free.
9. **Prepare handoff.** List changed paths, commits, commands/results,
   deviations, incomplete work, and `Next: devflow-review` when an independent
   or final review is required/requested, or the named next stage. Stage
   completion does not authorize delivery or merge.

## Outputs

- Investigation: reproduction, logs, root cause, rejected alternatives, risk
  re-evaluation, recommended change note/spec/plan; no production fix.
- Implementation: code/tests, branch, commit SHAs, changed paths, risk-appropriate
  verification evidence, deviations, remaining work/blockers, and checkpoint or
  handoff state only when persisted (not a delivery claim).
- `Next: devflow-design-plan` after investigation unless a Lightweight change
  note or in-scope Standard plan is already recorded; `Next: devflow-review` at
  the exact HEAD when a review is required/requested, or
  `Next: devflow-checkpoint-resume`/the named next stage for a paused or
  partial checkpoint.

## Stop conditions and authorization

- Investigation would require a production-code change or sensitive action.
- High-risk implementation without an approved design/plan, or a required
  contract/precondition missing; Lightweight/Standard work outside the explicit
  task scope.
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
  Lightweight change note or in-scope Standard plan is already recorded.
- Implementation → exact-HEAD independent review when required/requested; final
  integration is the exact-HEAD gate when integrating. A completed stage is
  persisted only when recovery/handoff need exists, not automatically delivered
  as a PR or full CI. Design and stage reviews are on demand, not mandatory
  steps.
- The same Agent may continue within the current authorization; stop if the next
  stage needs a new authorization, an unavailable independent context, or an
  approval not covered by the task authorization.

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
