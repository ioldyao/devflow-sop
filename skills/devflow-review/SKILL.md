---
name: devflow-review
description: Use when an independent reviewer or fresh context must review a design artifact, stage/implementation checkpoint, or final exact-HEAD change against its devflow contract, disposition findings, and decide review readiness for a separately authorized next step. Not for authoring the fix, merging, or releasing.
license: MIT
compatibility: Requires the devflow-sop native Skills and the sibling skills/_shared references; no third-party skill pack.
metadata:
  devflow_stage: review
  devflow_contract: "v1"
  devflow_version: "0.4"
---

# devflow-review

## Purpose

Provide an independent review and validation verdict at a named scope and exact
revision when review is needed: on-demand design review, on-demand
stage/implementation review, or the final integration gate. A review may target
an artifact or checkpoint without a PR or base code diff. Findings go back to
the author/owner; the reviewer does not author the production fix or merge.

## When to use

- "Design review this spec/plan/design."
- "Review this stage or checkpoint."
- "Review this PR/branch."
- "Independent review."
- "Validate this change."
- "Is it ready to merge?"
- "Re-review the fixes."

## When not to use

- Authoring the implementation or fixing findings in the author's context.
- Merging/releasing.
- Treating a completed stage as automatically requiring a PR, full CI, or
  delivery review.
- A review with no scope or revision to bind to.
- Treating the author's inline self-review as independent review.

## Preconditions

- An explicit review scope and reviewable revision/SHA:
  - **Design review:** design/spec/plan/change-note artifact SHA plus the task
    contract, acceptance, and risk context. No PR or base code diff is required.
    On demand, not a mandatory stage.
  - **Stage/implementation review:** exact implementation or checkpoint SHA plus
    the risk-appropriate contract. No PR is required. On demand, not a
    mandatory stage.
  - **Final integration review:** exact final PR/HEAD SHA and base plus the
    complete task acceptance and required evidence. The exact-HEAD gate is not
    lowered.
- For implementation and final integration reviews: risk-appropriate contract —
  Lightweight explicit change note; Standard concise change note, short plan,
  or spec-plan recorded under the task authorization; High-risk approved design
  plus the necessary plan, risks, and rollback.
- For design review: the proposed design/spec/plan/change-note artifact plus
  the task contract, acceptance criteria, and risk context. Prior approval of
  that artifact is not required; design review informs approval and does not
  by itself approve implementation.
- For a Standard/High-risk review, a reviewer role/context independent of the
  implementer. A fresh session, another agent, or a human may satisfy this. The
  GitHub actor may be the same account; record the role/context evidence, not
  the account name alone.
- For final integration, reuse is allowed when a valid independent review
  already covers the same exact HEAD, acceptance scope, relevant baseline, and
  risk conditions; add only the integration facts (PR/CI/required checks,
  repository policy, merge authorization). A changed HEAD/contract/scope/risk
  requires review of the affected scope.
- Access to tests/validation commands and evidence applicable to the scope.
- No merge authorization implied.

Read:
- [stage ownership](../_shared/references/stage-ownership.md)
- [delivery selection](../_shared/references/delivery-selection.md)
- [risk](../_shared/references/risk-matrix.md)
- [authorization](../_shared/references/authorization-matrix.md)
- [evidence](../_shared/references/evidence-contract.md)
- [progress](../_shared/references/progress-maintenance.md)

## Inputs

- Issue contract and acceptance criteria.
- Review scope and target/base SHAs; risk-appropriate contract
  (spec/design/plan/change note) + SHA, or proposed artifact SHA for design
  review; prior valid review SHA when final integration reuses it.
- Diff (for implementation/final integration review) or artifact content (for
  design review).
- Test/validation commands and actual output, with execution mode.
- Prior review findings/dispositions and prior review scope.
- Risk level and required review depth.
- Implementer/reviewer role and fresh-context evidence.

## Procedure

1. **Bind scope and revision.** Record review scope (design, stage, final
   integration), issue, target SHA, base SHA when applicable,
   contract/artifact SHA, GitHub actor, implementer/reviewer roles, and whether
   the reviewer context is fresh. A design or stage review does not require a
   PR. For final integration, if a valid independent review already covers the
   same exact HEAD, acceptance scope, baseline, and risk conditions, reuse it and
   verify only the integration facts; if the head contains an evidence-only
   commit after the reviewed SHA, use the limited final-diff check from the
   evidence contract. Substantive changes require a new review of the affected
   scope.
2. **Read the contract and target.** Review changed behavior or design content,
   not just style. A design review does not pretend to verify code diff; a stage
   review does not pretend to be final integration acceptance.
3. **Check design/contract consistency.** Does the artifact or implementation
   follow the contract? Is any deviation recorded/approved?
4. **Check quality appropriate to scope.** For design review: boundaries,
   decisions, risks, acceptance/verification mapping, rollback when required.
   For stage/final implementation review: code/architecture quality, error
   handling, security, concurrency, dead code, unnecessary abstraction.
5. **Check tests and validation.** Apply risk-appropriate regression proof,
   acceptance mapping, negative cases, and actual output. Do not demand
   ceremonial RED/GREEN where existing coverage or project constraints make it
   low-value. Distinguish `implementer_executed`, `reviewer_executed`,
   `reviewer_inspected`, `not_executed`/`not_verified`, and `not_applicable` for
   design-only review.
6. **Check spec drift.** Map changed behavior/design to the spec/change note;
   record mismatches.
7. **Reuse or validate efficiently.** Use `reviewer_inspected` when valid
   deterministic evidence already exists at the exact revision and material
   environment conditions are unchanged. Re-run affected commands only when
   evidence is missing, stale, disputed, or required by risk; never call reading
   a report re-execution. Do not repeat unchanged full suites for role or stage
   ceremony.
8. **Disposition findings.** `fixed`, `not a finding`, `tracked follow-up`, or
   `declined` with reason. Critical/Important block the relevant next gate; Minor
   may be deferred with a record.
9. **Verdict.** `ready`, `needs fixes`, `incomplete`, or `blocked`, tied to the
   named scope and revision; state what was not verified. Standard/High-risk
   without the required independent review is `pending review`, not complete. A
   design or stage verdict is not final integration readiness; final integration
   verifies the exact HEAD and integration facts, reusing a valid same-HEAD
   review where the conditions above hold. Review approval alone never grants
   merge authorization.
10. **Handoff.** Return design findings to design revision/approval; stage
    findings to implementation; final integration findings to implementation or
    separately authorized delivery. On a new substantive commit, re-review the
    new exact HEAD for the applicable scope.

## Outputs

- Review report or existing review surface record with review scope, target SHA,
  base SHA when applicable, contract/artifact SHA, actor/roles, independence
  evidence, findings, dispositions, validation modes, unverified/not-applicable
  items, and verdict; reuse existing evidence rather than creating a duplicate
  report when it is already recorded at the exact revision.
- When an evidence-only commit follows the reviewed SHA, the original review
  binding and the final PR HEAD are recorded separately.
- Next-stage routing appropriate to scope:
  - design review → `devflow-design-plan` for revision or human approval;
  - stage review → `devflow-implement` for fixes or the next stage;
  - final integration review ready + authorized → `devflow-deliver`.
- Final integration verifies exact-HEAD acceptance and integration facts; it may
  reuse a valid independent review at the same exact HEAD, acceptance scope,
  baseline, and risk conditions without repeating the review. A stage/design
  verdict alone is not integration readiness.

## Stop conditions and authorization

- Review scope is ambiguous, or no revision/target is bound.
- No independent context/agent/human available for Standard/High-risk.
- A required spec/plan/contract is missing for implementation/final review.
- The revision changes during review.
- A validation command is unavailable or fails in a way that cannot be
  interpreted.
- The reviewer is asked to merge or approve without evidence, or to treat Ready
  PR/CI green as merge authorization.
- An evidence-only commit contains a substantive code/spec/plan/permission/
  acceptance change; stop and re-review the affected scope.
- A finding requires a product/architecture decision.
- A stage/design verdict is claimed as final integration readiness without
  exact-HEAD integration verification; or a PR/CI write is requested without its
  own authorization.

Review authorization does not include merge, release, deploy, PR creation, remote
CI-triggering actions, or production code edits. Tracker snapshot/lifecycle/close
writes are not performed here: route the proposed write through `devflow-task`
and the Issue #2 deterministic write contract; do not use an arbitrary
`gh issue edit`/`gh issue close`.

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

- Design/stage review findings → `devflow-design-plan`/`devflow-implement` as
  applicable; no implementation/PR/merge authorization.
- Stage/implementation findings → `devflow-implement`; no final acceptance or
  merge readiness.
- Final integration review ready (including valid same-HEAD reuse) →
  `devflow-deliver` with the exact HEAD and evidence, under separate
  authorization; merge still needs its own authorization.

## Progress update

After review/validation, update the Issue snapshot when authorized: review
scope, reviewed SHA, review report path/SHA, open findings, verdict, validation
modes, final PR HEAD when applicable, and next action. Route the write through
`devflow-task`; do not use an ad-hoc `gh issue edit`/`gh issue close`. Do not
write on every review edit.

## References

- Canonical shared: [stage ownership](../_shared/references/stage-ownership.md),
  [delivery selection](../_shared/references/delivery-selection.md),
  [risk](../_shared/references/risk-matrix.md),
  [authorization](../_shared/references/authorization-matrix.md),
  [evidence](../_shared/references/evidence-contract.md),
  [progress](../_shared/references/progress-maintenance.md),
  [spec](../_shared/references/spec-contract.md).
- Local: [review checklist](references/review-checklist.md),
  [finding dispositions](references/finding-dispositions.md).

## Tool invocation

See [the shared invocation contract](../_shared/references/tool-invocation.md). In an installed project use `python3 .devflow/bin/devflow.py`; in the canonical devflow-sop source checkout use `python3 -m devflow` with the same arguments.
