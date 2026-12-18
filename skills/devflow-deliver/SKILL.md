---
name: devflow-deliver
description: Use when an authorized devflow task needs a Draft or Ready PR, a push-only delivery, a design-only or investigation-only delivery, merge-fact verification, or an authorized Done/Not planned/Duplicate close. Never auto-merges or releases.
license: MIT
compatibility: Requires the devflow-sop native Skills and the sibling skills/_shared references; no third-party skill pack.
metadata:
  devflow_stage: deliver
  devflow_contract: "v1"
  devflow_version: "0.4"
---

# devflow-deliver

## Purpose

Prepare and verify delivery across explicit modes. Draft PR, Ready PR/review
surface, merge readiness, and actual merge are distinct facts. A Draft PR may
exist early only as optional explicit collaboration; stage completion does not
automatically invoke delivery, create a PR, or run full CI. Ready PR does not require merge authorization or completion of CI that only starts after Ready;
merge is always separate. Never auto-merge, release, deploy, force-push, or
delete recovery points, and never edit host CI configuration.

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
- A stage checkpoint, partial implementation persistence, or Agent handoff that
  has no explicit integration/PR request (use `devflow-checkpoint-resume` and
  the owning stage Skill).
- Creating a PR or pushing without authorization.
- Creating a PR merely because a stage completed.
- Editing host project CI configuration or triggers.
- Closing an issue before the selected delivery/termination fact is verified.
- Force-push, history rewrite, branch deletion, or destructive cleanup.

## Preconditions

By mode:

**CI-policy and PR-action boundary (all PR/push modes):**

- Before any CI-triggering PR action (creating a PR, updating a PR branch,
  Draft→Ready, Ready→Draft, or a PR metadata/state change) or any remote push,
  identify the host project's CI trigger policy and likely resource impact from
  project rules/docs and read-only CI configuration. Report known/unknown/expected
  impact. Never edit host CI configuration.
- A Draft PR, PR-free branch, or ordinary task-branch push is not automatically
  CI-free; host policy may trigger CI on branch pushes or other events.
- This is an information check within existing authorization, not a new
  permission gate. Do not re-ask an authorization already covered. If policy
  facts are unknown, report them and ask a focused factual question only when
  needed to judge policy fit/impact; if a known policy requires uncovered
  authorization or blocks the operation, stop and state the missing
  authorization.
- PR description maintenance, withdrawing Ready, closing, and similar PR
  operations follow their own authorization and the CI-impact rule; they do not
  mechanically require a new integration-intent decision.

**Draft PR (optional early collaboration; may run during design/implementation):**

- creating a Draft PR requires explicit, user-stated integration-delivery intent
  or an explicit request for early collaboration, plus PR authorization;
- updating an existing Draft PR (push, state, or metadata change) requires
  authorization for that operation and the CI-impact report; it does not
  require a fresh integration-intent decision;
- repository/base/head identity verified;
- CI-policy/resource impact identified/reported before writing;
- no claim of Ready/review readiness or merge readiness.

**Ready PR / review surface:**

- explicit authorization to mark the PR Ready (or PR authorization that covers
  it);
- repository/base/head identity verified; current summary and known blocking
  facts stated;
- CI-policy/resource impact identified/reported before the state change;
- review/validation may still be pending; checks that only start after Ready
  may still be running — they need not be complete for the Ready transition;
- no merge authorization is required, and no review approval or merge
  readiness is implied;
- Ready PR and Merge Ready are independent states.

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
- identify/report host CI policy and resource impact before pushing; an ordinary
  task branch without a PR may still trigger host CI;
- exact-HEAD review/validation per risk;
- remote SHA verification after push; do not edit host CI.

**Design-only / investigation-only:**

- explicit request for formal artifact/evidence delivery or closure; stage
  completion alone is not this mode;
- approved artifact/evidence and explicit closure decision;
- no code delivery, PR, or merge claim.

**PR metadata maintenance / withdraw Ready / close:**

- authorization for the specific PR operation and any repository policy;
- CI-policy/resource impact identified/reported if the operation can trigger
  CI;
- no mechanical new integration-intent decision; no merge/release implied.

**Not planned / Duplicate:**

- explicit termination authorization; duplicate reference where applicable.

Read:
- [stage ownership](../_shared/references/stage-ownership.md)
- [delivery selection](../_shared/references/delivery-selection.md)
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

1. **Verify identity, scope, intent, and mode.** Repository, base, head, issue,
   risk, and the exact delivery mode. For PR creation, verify explicit
   user-stated integration intent or an explicit early-collaboration request;
   do not infer it from stage completion. For PR state/metadata operations,
   verify authorization for that operation without mechanically requiring a new
   integration-intent decision. For any CI-triggering PR action or remote push,
   identify/report host CI policy and resource impact first; do not edit host
   CI.
2. **Draft PR mode.** Create a Draft PR only with explicit early-collaboration/
   integration intent and PR authorization; update an existing Draft PR under
   the authorization for that operation and the CI-impact report without a
   fresh integration-intent decision. Include problem, current evidence,
   CI-policy impact report, and next stage. Do not require review/CI completion;
   do not call it Ready or merge-ready. A Draft PR is not assumed CI-free.
3. **Ready PR / review surface.** With Ready-PR authorization, mark the PR
   Ready with problem, current evidence, risk, CI-policy impact report, and next
   stage. Do not require merge authorization or completion of checks that only
   start after Ready; those checks may still be running. Do not call it
   review-approved or merge-ready.
4. **PR metadata/withdraw/close.** Maintain descriptions, withdraw Ready, or
   close a PR only within authorization for that operation and repository
   policy; identify/report CI impact if it can trigger CI. No mechanical new
   integration intent is required; these actions do not imply merge/release.
   After the operation, verify the actual PR post-state (for example Draft/Ready
   state, description/head, open/closed/merged facts). If no write capability
   or post-write read is available, report the operation as not executed or
   unknown; never claim the description changed, Ready was withdrawn, or the PR
   was closed without observed post-state evidence.
5. **Merge readiness.** Separately verify exact-HEAD review/validation (or the
   limited evidence-only policy), required checks pass/absent, repository
   policy, risk approvals, and the separate merge authorization. Stale evidence
   blocks. Ready PR alone is not merge readiness.
6. **Verify checks.** Report pass/fail/pending/absent. No CI is `absent`, not
   green.
7. **Stop before actual merge without explicit merge authorization.** State the
   missing authorization. Do not merge on a general "ship" or Ready request.
8. **Merge only with explicit merge authorization.** Use repository policy; no
   force-push; no branch deletion unless separately authorized.
9. **Push-only mode.** Push only with explicit authorization; identify/report
   host CI policy/resource impact (including an ordinary branch with no PR);
   verify the actual remote SHA; record the durable boundary; do not imply a
   PR/review/merge.
10. **Design/investigation-only mode.** Record the artifact/evidence and close or
    leave open by explicit decision through `devflow-task`; no code delivery,
    PR, or merge.
11. **Termination.** Request `Not planned`/`Duplicate` only with authorization,
    through `devflow-task`; `Duplicate` requires the reference. Do not call
    `gh issue edit` or `gh issue close` directly.
12. **Verify the merge/close fact.** PR merged, merge commit SHA, target branch,
    required checks, issue state/status. A merge queue may change the commit.
13. **Report the durable boundary.** Draft PR, Ready PR, push, merged, closed,
    released, and deployed are distinct.

## Outputs

- Delivery mode and authorization record.
- PR URL/base/head or pushed SHA/remote branch, as applicable.
- Check facts and exact revisions.
- Verified Post-write PR/issue state when an operation was performed; explicit
  `not executed`/`unknown` when no write or post-write verification occurred
  (never claim an update, Ready withdrawal, close, or merge without evidence).
- Merge commit and verified target, when applicable.
- Issue state/status.
- `Next` only as authorized; no implicit release.

## Stop conditions and authorization

- Ready-PR authorization absent when asked to mark the PR Ready.
- PR creation lacks explicit user-stated integration intent or explicit
  early-collaboration request; stage completion alone is not intent.
- CI-policy/resource impact was not identified/reported for a CI-triggering PR
  action or remote push, or the operation would require editing host CI.
- A known project CI policy requires an uncovered authorization or blocks the
  operation; distinguish this from missing policy facts, which are reported
  without re-asking covered authorization.
- Review/validation stale or missing for merge readiness.
- Checks failed/pending for merge readiness; required-check configuration
  unknown blocks merge readiness (absence is reported explicitly).
- Merge authorization absent.
- High-risk human approval absent.
- Identity mismatch or base branch wrong.
- No write capability or no post-write observation for a claimed PR metadata,
  Ready-withdraw, close, push, or merge action: report not executed/unknown;
  never fabricate the post-state.
- Merge conflict or branch protection blocks.
- Push-only/design-only/investigation-only lacks explicit authorization.
- Tracker snapshot/lifecycle/close write lacks explicit authorization through
  `devflow-task`.
- Release/deploy/destructive operation requested without separate authority.

A bundled explicit task authorization may cover issue maintenance, code/tests,
staged commit/push, and explicitly requested PR operations; do not re-ask a
covered operation. It does not include merge, release, deploy, or destructive
environment operations. Code-change authorization alone does not include commit,
push, or PR. PR description maintenance, withdrawing Ready, and closing follow
their own authorization and CI-impact rules without a mechanical new
integration-intent decision. One explicit merge authorization satisfies both merge readiness and actual merge; verify the preconditions once, then execute
without asking for a second merge confirmation.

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

- Stage complete without explicit integration/delivery intent → persist through
  `devflow-checkpoint-resume` and the owning stage Skill, not this Skill.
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
  [delivery selection](../_shared/references/delivery-selection.md),
  [risk](../_shared/references/risk-matrix.md),
  [authorization](../_shared/references/authorization-matrix.md),
  [evidence](../_shared/references/evidence-contract.md),
  [progress](../_shared/references/progress-maintenance.md),
  [spec](../_shared/references/spec-contract.md).
- Local: [delivery execution details](references/delivery-modes.md).

## Tool invocation

See [the shared invocation contract](../_shared/references/tool-invocation.md). In an installed project use `python3 .devflow/bin/devflow.py`; in the canonical devflow-sop source checkout use `python3 -m devflow` with the same arguments.
