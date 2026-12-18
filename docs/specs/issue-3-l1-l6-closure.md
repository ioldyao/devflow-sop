# Issue #3 — L1–L6 integration closure

Status: **IMPLEMENTATION REVISION ACCEPTED FOR FINAL GATE.** This record applies
the limited L1–L6 review findings to the native Skill implementation. It does
not add a Skill, Python tool, provider, state store, controller, or host
adapter.

> **Issue #16 clarification (2026-12-18):** the historical L3 wording below
> used "risk-appropriate approved change note/short plan/spec-plan" for
> Standard. Current canonical rules clarify that in-scope Standard planning is
> recorded under explicit task authorization without a separate design-approval
> pause, while High-risk design approval remains required. See
> [`risk-matrix.md`](../../skills/_shared/references/risk-matrix.md). The
> original closure record is preserved.

- Repository: `ioldyao/devflow-sop`
- Branch: `design/issue-3-engineering-workflow`
- Pull request: [#9](https://github.com/ioldyao/devflow-sop/pull/9)
- Independent review basis for L1–L6: `d79718a5526289317f1a190e92f460723f739a66`
- W1–W10 review binding: `334c5992f9b739f44dca398d13bfe5468bc48a5c`
- W1–W10 closure commit: `b9cfe19`
- Base: `main` at `f29adf55113c54af242261fe222c01242d03796b`
- The review report records the reviewed implementation SHA. The final PR HEAD
  will be recorded in Issue #3 and PR #9 metadata after the evidence commit
  exists; the merge commit will be recorded there after merge. Neither is
  embedded in the committed evidence file, so no SHA self-reference cycle is
  created.

## 1. Review disposition summary

| ID | Finding | Disposition |
|---|---|---|
| L1 | Ready PR and merge were one precondition mode | Split **Draft PR**, **Ready PR / review surface**, **merge readiness**, and **actual merge** in `devflow-deliver` and the canonical authorization/evidence references. Ready PR requires Ready authorization, not merge authorization, and may precede post-Ready CI. Actual merge still requires exact-HEAD review/validation, required checks, repository policy, and separate merge authorization. One explicit merge authorization covers both merge readiness and actual merge, without a second confirmation. |
| L2 | Code changes/tests/local commits were one authorization bucket | Added distinct operation authorization for code modification, local test execution, commit, push, Draft PR, Ready PR, merge, tracker write, and release/deploy. A single instruction may bundle operations/stages; code authorization alone does not imply commit, push, or PR. |
| L3 | Standard implementation preconditions still implied a full approved design/plan | Unified the contract: Lightweight uses an explicit change note; Standard uses a risk-appropriate approved change note/short plan/spec-plan; High-risk uses an approved design plus necessary plan, risks, and rollback. No fixed document count replaces the contract. Standard independent review/validation is unchanged. |
| L4 | Stage Skills could be read as performing their own tracker writes | Stage Skills decide when a snapshot/lifecycle/close update is needed, but route the write through `devflow-task` and the Issue #2 deterministic write contract. Ad-hoc `gh issue edit`/`gh issue close` is prohibited. PR/push/merge keep their own authorization and repository rules. |
| L5 | Exact-HEAD invalidation lacked a bounded evidence-only policy | Added the limited unchanged-diff policy: substantive code/spec/plan/permission/acceptance changes require re-review; an evidence-only commit may use final-diff verification, retain the original review SHA, record the final PR HEAD in Issue/PR metadata outside the evidence file, avoid SHA self-reference, and must not claim old-revision tests as final-HEAD execution. |
| L6 | Behavior evidence did not cover L1–L5 and the evidence classification was ambiguous | Kept the original fresh-subagent evidence as local decision evaluation, not real host/GitHub E2E. Added minimal L1–L5 scenarios and fresh-context results; unexecuted host/GitHub E2E remains explicitly not verified. |

## 2. Scope and architecture confirmation

The revision preserves:

- GitHub issue status/type/risk/labels/dependencies/sub-issues as native facts;
- six native Skills with unique stage ownership;
- one canonical shared-reference set under `skills/_shared/references/`;
- no new production Python function or tool layer;
- no central controller, scheduler, local write queue, or second task state
  store;
- merge, release, deploy, and destructive operations as separate
  authorizations;
- Issue #4 ownership of Task Manifest/checkpoint/resume;
- Issue #5 ownership of installation/host adapters;
- Issue #6 ownership of real board/host/plugin/end-to-end acceptance;
- A01–A28 statuses unchanged.

## 3. Final gate

Before merge:

- run the full existing and new unittest suite;
- run `compileall`, relative-link checks, static Skill contract checks, and the
  sensitive-content scan;
- verify the four new Skills and existing `devflow-status`/`devflow-task`
  consistency;
- verify canonical shared references are linked, not copied;
- verify stage routing and operation authorization agree;
- verify no new production Python, mandatory third-party Skill dependency,
  controller, or second state store;
- verify README/roadmap/Issue/PR have no new status drift;
- record the actual commands, exit codes, behavior evidence, and unverified
  host/GitHub items.

Without a configured CI, report **CI absent**, not green.

## 4. Accepted closure statement

Issue #3 may state that:

- the risk-scaled native engineering workflow is implemented;
- the six native Skills and shared contracts are implemented;
- Feature/Bug/Refactor, design, implementation, review, validation, and
  multiple delivery modes are defined;
- static tests and locally executed decision scenarios have evidence.

Issue #3 does not claim:

- full real Feature/Bug E2E acceptance;
- real Skill discovery/trigger acceptance;
- multi-host or third-party plugin coexistence acceptance;
- remote checkpoint/fresh-clone recovery;
- installation/distribution or a real board;
- full A01–A28 acceptance.
