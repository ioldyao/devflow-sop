---
name: devflow-design-plan
description: Use when a nontrivial feature, bug fix, refactor, or design-only task needs risk classification, a spec decision, task decomposition, or a spec/design/plan/change note before implementation. Not for trivial edits, direct implementation, independent review, or merge.
license: MIT
compatibility: Requires the devflow-sop native Skills and the sibling skills/_shared references; no third-party skill pack.
metadata:
  devflow_stage: design-plan
  devflow_contract: "v1"
  devflow_version: "0.4"
---

# devflow-design-plan

## Purpose

Turn a ready task into a risk-appropriate, spec-anchored engineering contract:
a design, spec, plan, or lightweight change note. For Lightweight/Standard work
covered by an explicit task authorization, record the concise contract and
continue into implementation without a separate approval pause. Stop for
approval for High-risk work, design-only requests, or material product/spec
decisions.

## When to use

- "Design this feature."
- "Write a spec or plan for #N."
- "Classify the risk and tell me what artifacts we need."
- "Break this large feature into tasks/dependencies."
- "The design changed; update the spec and plan."
- "This refactor needs a plan."
- A Lightweight/Standard/High-risk task is READY and needs a risk-appropriate
  planning contract; High-risk always needs an approved design before sensitive
  implementation.

## When not to use

- A trivial typo/comment/formatting change that already has a clear change note.
- Direct implementation of a recorded plan, change note, or approved High-risk design (use `devflow-implement`).
- Independent review/validation (use `devflow-review`).
- Merge/release/deploy (use `devflow-deliver`).

## Preconditions

- A target issue or an explicit request with enough context.
- Read the live status/contract first with `devflow-status` and, when a
  readiness judgment is needed, `devflow-task`.
- The user explicitly requested design/planning, or authorized an in-scope
  Lightweight/Standard implementation/fix task whose planning is part of that
  work. A High-risk design still requires separate approval before sensitive
  implementation.
- The canonical shared references are available. If
  `skills/_shared/references/` is missing, stop and report it; do not invent a
  local copy.

Read:
- [stage ownership](../_shared/references/stage-ownership.md)
- [delivery selection](../_shared/references/delivery-selection.md)
- [risk matrix](../_shared/references/risk-matrix.md)
- [authorization](../_shared/references/authorization-matrix.md)
- [spec contract](../_shared/references/spec-contract.md)
- [evidence](../_shared/references/evidence-contract.md)
- [progress maintenance](../_shared/references/progress-maintenance.md)

## Inputs

- Issue number/URL, current snapshot, native status/type/risk.
- Repository rules (`AGENTS.md`/`CLAUDE.md`), project config.
- Existing specs/designs/plans at their paths/SHAs.
- Relevant code/test evidence; for a bug, authorized diagnosis evidence.
- Risk triggers and any suspected High-risk boundary.
- For large work: child-task candidates, native sub-issues/dependencies,
  acceptance criteria, and file/module conflict notes.

## Procedure

1. **Read live facts.** Use `devflow status --issue` and `devflow audit
   --issue`; do not reimplement their logic.
2. **Classify risk.** Apply the impact-based risk matrix. Record evidence.
   Unknown → Standard; a suspected High-risk boundary permits read-only
   investigation only. Broad API/CLI/dependency/CI categories are assessment
   signals, not automatic High-risk; classify by actual impact, security,
   compatibility, reversibility, data integrity, and blast radius.
3. **Choose the artifact.** New spec, update existing spec, delta/change note,
   or no new spec. Reuse an existing approved design/spec for a fix; do not
   recreate it. Lightweight uses an explicit change note. Standard uses a
   concise change note, short plan, or spec-plan when nontrivial; record it
   under the task authorization and do not pause for a separate approval unless
   it changes the spec/acceptance, exceeds scope, or escalates risk. High-risk
   requires an approved design plus the necessary plan, risks, and rollback. Do
   not substitute document count for the engineering contract.
4. **Inspect evidence.** Read relevant code/tests/documents. Do not design from
   the issue text alone. For a bug with unknown root cause, route to
   `devflow-implement` investigate mode first.
5. **Decompose only when useful.** For large work, write an optional
   decomposition map: child tasks, acceptance criteria, native
   sub-issue/dependency suggestions, file-conflict/parallel-readiness notes, and
   execution order. This is planning evidence, not a second state store. Do not
   create `.claude/prds`/`.claude/epics` or local frontmatter authority.
6. **Write the artifact.** Use the project's existing structure. Lightweight:
   explicit change note. Standard: risk-appropriate change note/short
   plan/spec-plan with acceptance and validation. High-risk: design with
   acceptance, validation, risks/security, and rollback.
7. **Check consistency.** Every acceptance criterion maps to verification; every
   task maps to a decision. Flag unresolved decisions and any native
   parent/sub-issue/dependency writes that need separate authorization.
8. **Approve only where required.** High-risk work, design-only work,
   spec/acceptance changes outside scope, or unresolved product/architecture
   decisions present the approach, alternatives, risk, and open decisions and
   stop for approval. For in-scope Lightweight/Standard implementation work
   covered by the task authorization, record the concise contract and continue;
   do not ask for a separate design approval.
9. **Persist only when useful or required.** Record stage progress in the
   existing Issue snapshot/artifact when authorized. Use
   `devflow-checkpoint-resume`/Task Manifest/Handoff only for actual
   recovery/handoff need or an explicit request; do not create all persistence
   surfaces merely because a stage completed. Design-stage completion is not
   task completion; do not create a PR, start full CI, merge, or close the task
   merely because the design stage finished.
10. **Explicit early-collaboration Draft PR only.** Only when the user
    explicitly requests early collaboration or states integration-delivery
    intent, and PR authorization covers it, use `devflow-deliver` Draft PR mode
    to expose the design/plan. Apply the CI-impact boundary in
    [delivery selection](../_shared/references/delivery-selection.md); never
    edit host CI. A Draft PR is not automatically CI-free and is not
    Ready/merge-ready. A document PR is valid when the document itself is an
    explicitly integratable deliverable.
11. **On revision.** Update the artifact, mark old revisions superseded where
    appropriate, and invalidate affected review/validation evidence.

## Outputs

- Design/spec/plan/change-note path + SHA (or proposed path).
- Risk level with triggers.
- Spec decision and rationale.
- Acceptance criteria and verification strategy.
- Optional decomposition/dependency/conflict map and proposed native links.
- Stage-completion/persistence state when authorized (checkpoint/snapshot
  reference, remaining work, next stage); not a task-delivery claim.
- Open decisions and recommendation.
- `Next: devflow-implement` when the contract is ready and the task authorization covers implementation (High-risk only after approval), or `Next: devflow-task` if the contract is not ready. A design review or persistence step is optional/on-demand, never an automatic mandatory gate.

## Stop conditions and authorization

Stop when:

- the issue is not READY and the user has not accepted a named gap;
- the request is actually implementation or review;
- a High-risk decision lacks human approval, or a suspected High-risk boundary
  is being treated as confirmed without evidence;
- required evidence is unavailable;
- the scope needs a new subsystem or cross-repository work not authorized;
- a provider route is selected but unavailable;
- PR creation is requested without explicit integration/collaboration intent or
  without its own authorization; a PR update/push lacks its own operation/push
  authorization or CI-impact awareness; or a CI-triggering PR action would
  require editing host CI configuration or uncovered authorization.

Design/planning authorization is not commit/push, PR, merge, release, or
tracker authorization. A direct task implementation authorization for
Lightweight/Standard covers in-scope planning, implementation, tests, review
coordination, and fixes; it does not expand to commit, push, PR, merge, or
release. For High-risk or a spec/acceptance-level change, keep the separate
approval gate. Code-change authorization alone does not imply commit, push, or
PR.

Tracker snapshot/lifecycle/close writes are not performed here. Route the
proposed write through `devflow-task` and the Issue #2 deterministic write
contract; do not use an arbitrary `gh issue edit`/`gh issue close`.

## Failure and backtrack

- `NEEDS_CONTRACT_WORK` → `devflow-task`.
- `BLOCKED` → report; do not design around it.
- New evidence invalidates the approach → revise; re-approve only when the risk
  or contract requires approval.
- Spec/design conflict → stop; do not silently choose.
- A bug investigation is insufficient → return to `devflow-implement`
  investigate mode.

## Handoff

Hand off to `devflow-implement` with the exact artifact SHA when the task
authorization covers implementation; High-risk still requires approval first.
Stage completion alone does not authorize a PR, full CI, or delivery; when any
persistence is needed, use the existing Issue snapshot or
checkpoint/handoff contract. The same Agent may continue into implementation
when the current authorization covers it and no stop condition applies;
otherwise stop. Do not require a manual Skill invocation between stages when
the authorization already covers the bundle.

## Progress update

After design completion/approval or a stage checkpoint, update the Issue
snapshot when authorized: current stage, design/spec/plan path + SHA, approval
state, completed/remaining/blockers/next, and missing authorizations. Specify
the review context (for example design review) when `In review` is used. Route
the write through `devflow-task`; do not use an ad-hoc `gh issue edit`/`gh issue
close`. Do not write on every edit.

## References

- Canonical shared: [stage ownership](../_shared/references/stage-ownership.md),
  [delivery selection](../_shared/references/delivery-selection.md),
  [risk](../_shared/references/risk-matrix.md),
  [authorization](../_shared/references/authorization-matrix.md),
  [spec](../_shared/references/spec-contract.md),
  [evidence](../_shared/references/evidence-contract.md),
  [progress](../_shared/references/progress-maintenance.md).
- Local: [plan template](references/plan-template.md),
  [change note](references/change-note-template.md),
  [decomposition](references/decomposition.md),
  [spec drift](references/spec-drift.md).

## Tool invocation

See [the shared invocation contract](../_shared/references/tool-invocation.md). In an installed project use `python3 .devflow/bin/devflow.py`; in the canonical devflow-sop source checkout use `python3 -m devflow` with the same arguments.
