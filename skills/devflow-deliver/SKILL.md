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

Prepare and verify delivery across explicit modes. Draft PR, Ready PR/review
surface, merge readiness, and actual merge are distinct facts. A Draft PR may
exist early; Ready PR does not require merge authorization; merge is always
separate. Never auto-merge, release, deploy, force-push, or delete recovery
points.

## When to use

- "Create/update a Draft PR."
- "Mark the PR Ready for review."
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
- no claim of Ready/review readiness or merge readiness.

**Ready PR / review surface:**

- explicit authorization to mark the PR Ready (or PR authorization that covers
  it);
- repository/base/head identity verified; current summary and known blocking
  facts stated;
- review/validation may still be pending; checks that only start after Ready
  may still be running;
- no merge authorization is required, and no review approval or merge
  readiness is implied.

**Merge readiness:**

- approved review and validation at the exact HEAD (or the limited
  evidence-only unchanged-diff policy in the evidence contract);
- required checks passed or explicitly absent; required-check configuration
  known;
- repository policy and risk approvals satisfied;
- separate merge authorization obtained.

**Actual merge:**

- the same explicit merge authorization recorded at merge readiness covers
  execution; do not ask for a second merge confirmation;
- repository policy (including branch protection or merge queue) followed;
- High-risk human approval where required;
- merge fact verified against the actual merge commit.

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
3. **Ready PR / review surface.** With Ready-PR authorization, mark the PR
   Ready with problem, current evidence, risk, and next stage. Do not require
   merge authorization or all post-Ready checks. Do not call it review-approved
   or merge-ready.
4. **Merge readiness.** Separately verify exact-HEAD review/validation (or the
   limited evidence-only policy), required checks pass/absent, repository
   policy, risk approvals, and the separate merge authorization. Stale evidence
   blocks.
5. **Verify checks.** Report pass/fail/pending/absent. No CI is `absent`, not
   green.
6. **Stop before actual merge without explicit merge authorization.** State the
   missing authorization. Do not merge on a general "ship" or Ready request.
7. **Merge only with explicit merge authorization.** Use repository policy; no
   force-push; no branch deletion unless separately authorized.
8. **Push-only mode.** Push only with explicit authorization; verify the actual
   remote SHA; record the durable boundary; do not imply a PR/review/merge.
9. **Design/investigation-only mode.** Record the artifact/evidence and close or
   leave open by explicit decision through `devflow-task`; no code delivery.
10. **Termination.** Request `Not planned`/`Duplicate` only with authorization,
    through `devflow-task`; `Duplicate` requires the reference. Do not call
    `gh issue edit` or `gh issue close` directly.
11. **Verify the merge/close fact.** PR merged, merge commit SHA, target branch,
    required checks, issue state/status. A merge queue may change the commit.
12. **Report the durable boundary.** Draft PR, Ready PR, push, merged, closed,
    released, and deployed are distinct.

## Outputs

- Delivery mode and authorization record.
- PR URL/base/head or pushed SHA/remote branch, as applicable.
- Check facts and exact revisions.
- Merge commit and verified target, when applicable.
- Issue state/status.
- `Next` only as authorized; no implicit release.

## Stop conditions and authorization

- Ready-PR authorization absent when asked to mark the PR Ready.
- Review/validation stale or missing for merge readiness.
- Checks failed/pending for merge readiness; required-check configuration
  unknown blocks merge readiness (absence is reported explicitly).
- Merge authorization absent.
- High-risk human approval absent.
- Identity mismatch or base branch wrong.
- Merge conflict or branch protection blocks.
- Push-only/design-only/investigation-only lacks explicit authorization.
- Tracker snapshot/lifecycle/close write lacks explicit authorization through
  `devflow-task`.
- Release/deploy/destructive operation requested without separate authority.

A bundled task authorization may cover issue maintenance, code/tests, staged
commit/push, Draft PR creation, and Ready PR. It does not include merge,
release, deploy, or destructive environment operations. Code-change
authorization alone does not include commit, push, or PR. One explicit merge
authorization satisfies both merge readiness and actual merge; verify the
preconditions once, then execute without asking for a second merge
confirmation.

Tracker snapshot/lifecycle/close writes are not performed by this Skill with an
ad-hoc `gh issue edit`/`gh issue close`. Route the proposed write through
`devflow-task` and the Issue #2 deterministic write contract (identity,
permission, execution-owner/conflict checks, post-read, and
unknown/partial outcomes).

## Failure and backtrack

- Checks fail → return to implement; new review required. Pending post-Ready
  checks are not a Ready-PR failure; they block merge readiness only when
  required.
- Merge conflict → stop; do not force.
- PR head changed → invalidate review/checks. An evidence-only commit may use
  the limited final-diff policy; a substantive change requires re-review.
- Issue close fails after merge → report Issue drift; the merge fact remains.
- Merge queue commit differs → verify the actual merge commit.
- Push-only push rejected → report conflict; do not force-push.

## Handoff

- Draft PR → return to design/implementation; no merge.
- Ready PR → review/validation surface; merge remains separately authorized.
- Merge/close → verify facts and stop; no release/deploy.
- The same Agent may continue only within the current authorization.

## Progress update

After a Draft/Ready PR, push-only delivery, merge, close, or termination, update
the Issue snapshot when authorized: mode, PR/push/merge facts, review/validation
status, remaining follow-ups, next action. Route the write through
`devflow-task`; do not use an ad-hoc `gh issue edit`/`gh issue close`.

## References

- Canonical shared: [stage ownership](../_shared/references/stage-ownership.md),
  [risk](../_shared/references/risk-matrix.md),
  [authorization](../_shared/references/authorization-matrix.md),
  [evidence](../_shared/references/evidence-contract.md),
  [progress](../_shared/references/progress-maintenance.md),
  [spec](../_shared/references/spec-contract.md).
- Local: [delivery modes](references/delivery-modes.md).

## Tool invocation

See [the shared invocation contract](../_shared/references/tool-invocation.md). In an installed project use `python3 .devflow/bin/devflow.py`; in the canonical devflow-sop source checkout use `python3 -m devflow` with the same arguments.
