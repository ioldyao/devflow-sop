---
name: devflow-deliver
description: Use when an authorized devflow task needs a Draft or Ready PR, a push-only delivery, a design-only or investigation-only delivery, merge-fact verification, or an authorized Done/Not planned/Duplicate close. Never auto-merges or releases.
license: MIT
compatibility: Requires the devflow-sop native Skills and the sibling skills/_shared references; no third-party skill pack.
metadata:
  devflow_stage: deliver
  devflow_contract: "v1"
  devflow_version: "0.3"
---

# devflow-deliver

## Purpose

Prepare and verify delivery across explicit modes. A Draft PR may exist early;
merge is always separate. Never auto-merge, release, deploy, force-push, or
delete recovery points.

## When to use

- "Create/update a Draft PR."
- "Create a PR."
- "Ship this branch" (prepare delivery; merge remains separate).
- "Deliver push-only."
- "Verify the merge."
- "Close the issue with Done/Not planned/Duplicate."

## When not to use

- Automatic merge/release/deploy.
- Creating a PR or pushing without authorization.
- Closing an issue before the selected delivery/termination fact is verified.
- Force-push, history rewrite, branch deletion, or destructive cleanup.

## Preconditions

By mode:

**Draft PR (may run during design/implementation):**

- task-level authorization to create/update the Draft PR;
- repository/base/head identity verified;
- no claim of review readiness or merge readiness.

**Ready PR / merge:**

- approved review and validation at the exact HEAD;
- required checks known (or explicitly absent);
- task-level authorization for PR/push; separate merge authorization;
- High-risk human approval where required.

**Push-only:**

- explicit push-only authorization;
- exact-HEAD review/validation per risk;
- remote SHA verification after push.

**Design-only / investigation-only:**

- approved artifact/evidence and explicit closure decision;
- no code delivery or merge claim.

**Not planned / Duplicate:**

- explicit termination authorization; duplicate reference where applicable.

Read:
- [stage ownership](../_shared/references/stage-ownership.md)
- [risk](../_shared/references/risk-matrix.md)
- [authorization](../_shared/references/authorization-matrix.md)
- [evidence](../_shared/references/evidence-contract.md)
- [progress](../_shared/references/progress-maintenance.md)
- [spec contract](../_shared/references/spec-contract.md)

## Inputs

- Delivery mode and authorization record.
- PR/branch/push target, base, head SHA.
- Review report and validation evidence at the head, when required.
- Required checks and observed results.
- Merge authorization/approval record, when applicable.
- Issue closure/termination intent and duplicate reference if applicable.

## Procedure

1. **Verify identity, scope, and mode.** Repository, base, head, issue, risk,
   and the exact delivery mode.
2. **Draft PR mode.** Create/update the Draft PR with problem, current evidence,
   and next stage. Do not require review/CI completion; do not call it Ready or
   merge-ready.
3. **Ready/merge mode.** Verify exact-HEAD review/validation and checks; stale
   evidence blocks. Include problem, fix, evidence, risk, review/validation
   links, and test results.
4. **Verify checks.** Report pass/fail/pending/absent. No CI is `absent`, not
   green.
5. **Stop before merge.** State the required separate authorization. Do not
   merge on a general "ship" request.
6. **Merge only with explicit authorization.** Use repository policy; no
   force-push; no branch deletion unless separately authorized.
7. **Push-only mode.** Push only with explicit authorization; verify the actual
   remote SHA; record the durable boundary; do not imply a PR/review/merge.
8. **Design/investigation-only mode.** Record the artifact/evidence and close or
   leave open by explicit decision; no code delivery.
9. **Termination.** Apply `Not planned`/`Duplicate` only with authorization;
   `Duplicate` requires the reference.
10. **Verify the merge/close fact.** PR merged, merge commit SHA, target branch,
    required checks, issue state/status. A merge queue may change the commit.
11. **Report the durable boundary.** Draft PR, Ready PR, push, merged, closed,
    released, and deployed are distinct.

## Outputs

- Delivery mode and authorization record.
- PR URL/base/head or pushed SHA/remote branch, as applicable.
- Check facts and exact revisions.
- Merge commit and verified target, when applicable.
- Issue state/status.
- `Next` only as authorized; no implicit release.

## Stop conditions and authorization

- Review/validation stale or missing for Ready/merge.
- Checks failed/pending or required-check configuration unknown.
- Merge authorization absent.
- High-risk human approval absent.
- Identity mismatch or base branch wrong.
- Merge conflict or branch protection blocks.
- Push-only/design-only/investigation-only lacks explicit authorization.
- Release/deploy/destructive operation requested without separate authority.

Task-level authorization may cover issue maintenance, code/tests, staged
commit/push, Draft PR/PR creation. It does not cover merge, release, deploy, or
destructive environment operations.

## Failure and backtrack

- Checks fail → return to implement; new review required.
- Merge conflict → stop; do not force.
- PR head changed → invalidate review/checks.
- Issue close fails after merge → report Issue drift; the merge fact remains.
- Merge queue commit differs → verify the actual merge commit.
- Push-only push rejected → report conflict; do not force-push.

## Handoff

- Draft PR → return to design/implementation; no merge.
- Ready PR → review/validation, then stop for separate merge authorization.
- Merge/close → verify facts and stop; no release/deploy.
- The same Agent may continue only within the current authorization.

## Progress update

After a Draft/Ready PR, push-only delivery, merge, close, or termination, update
the Issue snapshot when authorized: mode, PR/push/merge facts, review/validation
status, remaining follow-ups, next action.

## References

- Canonical shared: [stage ownership](../_shared/references/stage-ownership.md),
  [risk](../_shared/references/risk-matrix.md),
  [authorization](../_shared/references/authorization-matrix.md),
  [evidence](../_shared/references/evidence-contract.md),
  [progress](../_shared/references/progress-maintenance.md),
  [spec](../_shared/references/spec-contract.md).
- Local: [delivery modes](references/delivery-modes.md).
