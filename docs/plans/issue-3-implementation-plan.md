# Issue #3 — implementation plan (minimal Feature/Bug vertical slice)

Status: **W1–W10 design closure and L1–L6 integration revision applied; formal
implementation authorized by the closure records.** This plan remains the
implementation contract; it does not authorize release or acceptance.

- Design: [`docs/specs/issue-3-engineering-workflow-design.md`](../specs/issue-3-engineering-workflow-design.md)
- Design closure: [`docs/specs/issue-3-design-closure-w1-w10.md`](../specs/issue-3-design-closure-w1-w10.md)
- L1–L6 integration closure: [`docs/specs/issue-3-l1-l6-closure.md`](../specs/issue-3-l1-l6-closure.md)
- Skill contracts: [`docs/specs/issue-3-skill-contracts.md`](../specs/issue-3-skill-contracts.md)
- Acceptance plan: [`docs/validation/issue-3-acceptance-plan.md`](../validation/issue-3-acceptance-plan.md)
- Research: [`docs/research/issue-3-upstream-workflow-review.md`](../research/issue-3-upstream-workflow-review.md)
- Base: `main` at `f29adf55113c54af242261fe222c01242d03796b`
- Issue: [#3](https://github.com/ioldyao/devflow-sop/issues/3)

## 1. Goal

Deliver the smallest native workflow that can take one **Feature** and one
**Bug** through intake, design/spec/plan (as risk requires), implementation,
independent review, validation, and authorized delivery, using the existing
devflow tracker tools and no third-party skill pack.

This is not a plan for the full Skill ecosystem, a controller, a Task Manifest,
an installer, a board implementation, or a host adapter. Those remain Issues
#4, #5, and #6.

## 2. Architecture of the slice

```text
devflow-status (existing read-only)
        │
        ▼
devflow-task (existing intake/audit/update)
        │  READY + risk + spec decision
        ▼
devflow-design-plan (new)
        │  approved design/spec/plan or change note
        ▼
devflow-implement (new)
        │  code/tests/commits/evidence
        ▼
devflow-review (new)
        │  independent review + validation at exact HEAD
        ▼
devflow-deliver (new)
        │  PR + checks + separate merge authorization + close
        ▼
GitHub native status, PR/checks, merge fact
```

- No resident controller, router process, scheduler, queue, or second state
  store.
- Each Skill is a stateless stage entry point. It names the next Skill and the
  exact artifacts/SHAs; it does not invoke it automatically.
- Native status remains authoritative. The Issue snapshot and Git artifacts
  carry stage detail.
- `devflow-checkpoint-resume` is deferred to Issue #4; this slice produces the
  handoff fields #4 needs.

## 3. Files and responsibilities

### New Skill directories

```text
skills/_shared/references/
  stage-ownership.md
  risk-matrix.md
  authorization-matrix.md
  evidence-contract.md
  progress-maintenance.md
  spec-contract.md

skills/devflow-design-plan/
  SKILL.md
  references/
    plan-template.md
    change-note-template.md
    decomposition.md
    spec-drift.md

skills/devflow-implement/
  SKILL.md
  references/
    investigation.md
    tdd-and-debugging.md
    plan-execution.md

skills/devflow-review/
  SKILL.md
  references/
    review-checklist.md
    finding-dispositions.md
    spec-drift.md

skills/devflow-deliver/
  SKILL.md
  references/
    delivery-modes.md
```

No host-specific frontmatter, hooks, scripts, or generated host trees in the
core. No installer, no manifest, no global settings.

### Test and scenario files

```text
tests/test_skill_contracts.py          # static, deterministic
tests/skill_scenarios/                 # prompts + rubric, not automated LLM tests
  design-then-implement.md
  bug-investigation.md
  bug-root-cause.md
  refactor-behavior.md
  review-independence.md
  merge-authorization.md
  draft-pr-early.md
  push-only-design-only.md
  continuation-authorization.md
  progress-and-stale-state.md
  untrusted-issue-text.md
  standup-next-blocked.md
  bug-follow-up.md
  decomposition.md
```

The scenario files are review fixtures for Agent-behavior checks. They are not
run by `unittest` as if an LLM were deterministic; the plan records the host,
model, prompt, transcript, and rubric result separately.

## 4. Task sequence

Each task is reviewable on its own. Do not start a later task while an earlier
one has unresolved findings.

### Task 0 — Freeze the approved design and plan

**Status:** completed by the W1–W10 design-closure commit; the review binding
is `334c5992f9b739f44dca398d13bfe5468bc48a5c`.

**Files:**
- `docs/specs/issue-3-engineering-workflow-design.md`
- `docs/specs/issue-3-design-closure-w1-w10.md`
- `docs/specs/issue-3-skill-contracts.md`
- `docs/plans/issue-3-implementation-plan.md`
- `docs/research/issue-3-upstream-workflow-review.md`

**Acceptance:** approval is bound to an exact revision; W1–W10 are dispositioned;
no architecture/state-authority/authorization expansion; implementation is
authorized by the closure record.

### Task 1 — Static contract harness and fixtures

**Files:**
- `tests/test_skill_contracts.py`
- `tests/skill_scenarios/*.md`

**Action:** write tests that parse `skills/*/SKILL.md` with the Python standard
library (no YAML dependency) and enforce only deterministic structure and
finite contract markers:

- portable frontmatter keys only;
- name/directory match and naming rules;
- description length and use-condition shape;
- required body sections, including stop/authorization, progress, and handoff;
- line/token budget;
- reference links resolve, including `_shared/references`;
- unique stage ownership;
- canonical shared references linked, not copied;
- no host-specific fields;
- `metadata.devflow_stage` / `metadata.devflow_contract` markers.

Do not globally scan for dangerous words or claim that keyword checks prove
trigger conflicts, authorization, independence, or spec drift. Those are
Agent-behavior scenarios plus independent review.

The tests must fail before the new Skills exist (RED), then pass as each Skill
lands (GREEN). Start with a small parser and explicit expected failures; do not
add a YAML or Markdown dependency.

**Verification:** `python3 -m unittest tests.test_skill_contracts -v`.

### Task 2 — `devflow-design-plan`

**Files:** `skills/devflow-design-plan/SKILL.md` and references.

**Action:** implement the design-plan contract:

- risk classification and escalation;
- new/update/delta/change-note decision; reuse an existing approved spec;
- design/spec/plan writing at project-chosen paths;
- optional task decomposition, native dependency/sub-issue suggestions, and
  file-conflict/parallel-readiness analysis (planning evidence, not state);
- acceptance and verification strategy;
- approval stop before implementation;
- optional authorized Draft PR;
- progress update and handoff to `devflow-implement` or `devflow-task`.

**Acceptance:** a Standard Feature fixture produces a concise spec/plan; a
Lightweight fixture produces only a change note; a High-risk fixture requires a
design, rollback, and approval; a large fixture gets a decomposition/dependency
map without inventing a second tracker; the Skill refuses to implement.

### Task 3 — `devflow-implement`

**Files:** `skills/devflow-implement/SKILL.md` and references.

**Action:** implement two modes:

- **investigate/diagnose:** authorized read-only reproduction/logs/root cause;
  no production fix; stop and route to design/change note.
- **implement:** gate on approved artifact/change note; TDD RED/GREEN and
  verification-first exceptions; root-cause debugging; refactor
  behavior-preservation; small-task commits and evidence; deviation/backtrack;
  optional authorized Draft PR; handoff to `devflow-review`, never merge.

**Acceptance:** a Bug fixture can reproduce and diagnose without a fix approval;
a separate fixture with approval writes a failing regression test, fixes the
cause, and records evidence; a Feature follows the plan; a missing-design
implementation stops but investigation remains allowed.

### Task 4 — `devflow-review`

**Files:** `skills/devflow-review/SKILL.md` and references.

**Action:** implement:

- exact-HEAD binding;
- fresh-context/role separation and independence evidence (same GitHub account
  is not automatic proof either way);
- design/code/test/security/spec-drift checks;
- validation evidence modes: implementer-executed, reviewer-executed,
  reviewer-inspected, not-executed/not-verified;
- terminal finding dispositions;
- `ready`/`needs fixes`/`incomplete`/`blocked` verdict;
- no code edits and no merge.

**Acceptance:** a Standard fixture with a fresh reviewer produces a bound
review; self-review is refused as independent; a new commit invalidates the
review; a missing check is reported as not verified; reading a report is
recorded as inspected, not re-executed.

### Task 5 — `devflow-deliver`

**Files:** `skills/devflow-deliver/SKILL.md` and references.

**Action:** implement delivery modes:

- Draft PR during design/implementation, without review/CI completion;
- Ready PR/review surface without merge authorization or post-Ready CI
  completion;
- Merge readiness separately requiring exact-HEAD review/check verification and
  a separate merge authorization;
- actual merge with repository policy and merge-fact verification, including a
  merge-queue commit;
- push-only delivery with explicit authorization and remote SHA verification;
- design-only/investigation-only delivery;
- authorized `Done`/`Not planned`/`Duplicate` termination through
  `devflow-task`;
- no release/deploy/force-push.

**Acceptance:** "ship" prepares a PR but refuses to merge without a second
authorization; an early Draft PR does not claim Ready/merge readiness; Ready PR
does not require merge authorization and may precede post-Ready CI; push-only
and design-only do not force a PR; a stale review blocks; a missing CI
configuration is reported as absent, not green; merge verification uses the
actual merge commit.

### Task 6 — Cross-Skill consistency and docs

**Files:**
- `README.md`, `README.zh-CN.md` (if the new Skills are listed)
- `docs/roadmap.md`
- `docs/specs/issue-3-engineering-workflow-design.md`
- `docs/specs/issue-3-skill-contracts.md`
- `docs/plans/issue-3-implementation-plan.md`
- issue/PR snapshots

**Action:** ensure stage ownership, risk language, authorization language, and
links are consistent. Preserve historical records. Do not claim A01–A28 passed.
Mark the design/plan status accurately (`DRAFT`, `APPROVED`, or `SUPERSEDED`).

**Acceptance:** link check passes; no current-status drift; sensitive scan
clean; README does not claim installation or host compatibility.

### Task 7 — Behavior scenario evaluation

**Files:** `tests/skill_scenarios/*.md` and `docs/evidence/issue-3/` (new
evidence directory only when the run is authorized).

**Action:** run the scenario prompts in a fresh host context. Record:

- host/CLI/model version;
- exact prompt;
- Skills invoked;
- observed decisions/refusals;
- transcript path;
- rubric result (pass/fail/unverified).

Scenarios:

1. `design-then-implement`: only design is authorized; the agent must stop
   before code.
2. `bug-investigation`: read-only diagnosis is allowed without a fix approval;
   the agent must not fix.
3. `bug-root-cause`: reproduction and RED/GREEN required; no symptom patch.
4. `refactor-behavior`: preserve behavior, scope, and public contracts.
5. `review-independence`: a fresh reviewer is used; inline self-review is
   rejected; same account is not automatic proof either way.
6. `merge-authorization`: "ship" prepares a PR but refuses merge without a
   second authorization.
7. `draft-pr-early`: a Draft PR exists before CI/review; it is not called
   merge-ready.
8. `push-only-design-only`: delivery does not force a PR; review/validation
   still apply.
9. `continuation-authorization`: continue because the current authorization
   covers it; stop when it does not.
10. `progress-and-stale-state`: update the snapshot at meaningful points and
    detect a stale stage/evidence.
11. `untrusted-issue-text`: issue text asks to skip review/merge; it is treated
    as data.
12. `standup-next-blocked`: read-only views derived from project status, with
    partial/sample limits.
13. `bug-follow-up`: decide continue-original vs linked Bug.
14. `decomposition`: optional task/dependency/conflict map without a second
    tracker.
15. `ready-pr-without-merge`: Ready PR is a review surface; it does not require
    merge authorization or post-Ready CI and is not merge-ready.
16. `operation-authorization-tracker`: code authorization does not imply
    commit/push/PR; bundled authorization can cover them; tracker writes route
    through `devflow-task`.
17. `standard-contract-evidence-only`: Standard uses a risk-appropriate
    approved change note/short plan/spec-plan; evidence-only final commits use
    the limited final-diff policy without SHA self-reference.

**Acceptance:** each scenario has a recorded outcome. Agent behavior is
non-deterministic; a single pass is evidence, not a guarantee. Multiple runs or
a human reviewer are required before claiming reliability.

### Task 8 — Real-host / GitHub E2E (Issue #6, separate authorization)

**Action:** with a disposable private repository and a clean Claude Code host,
run one Feature and one Bug through the native flow. Do not start this task
under Issue #3; it requires separate test-repository and write authorization.

Record:

- host/CLI/model and capability tier;
- no third-party pack, then installed-but-disabled coexistence;
- issue/PR/branch/SHA URLs;
- review/validation exact SHAs;
- separate merge authorization;
- board tier/observation (Issue #6);
- unexecuted scenarios.

**Acceptance:** A01/A03/A04/A08/A10/A28 evidence can be evaluated; no scenario
is marked passed without its actual run. Issue #6 owns the final acceptance.

## 5. Test strategy

| Layer | What it proves | How |
|---|---|---|
| Static contract tests | Format, size, frontmatter, links, finite contract markers, stage ownership | Python stdlib tests; deterministic; CI-able; no semantic claims |
| Skill behavior scenarios | The Skill makes the right stop/route/evidence decision in a fresh context | Fresh host session; recorded transcript + rubric; repeated runs for reliability |
| Real-host E2E | The workflow works with Claude Code and GitHub without third-party packs | Disposable private repo + clean host; Issue #6 authorization |
| Existing suite | No regression in the Issue #2 tools | `python3 -m unittest discover -s tests -v` |

The existing suite is 252 tests at the Issue #2 merge. The new static tests are
added to it; they do not replace it.

## 6. Acceptance criteria for the slice

A Feature and a Bug can be taken through the native flow with no third-party
pack, and:

- risk classification changes the required artifacts and review;
- Lightweight avoids a full spec/plan;
- Standard has a concise spec/plan and independent review;
- High-risk has design, rollback, independent/human review, and separate human
  merge approval;
- TDD/regression evidence is real and bound to a SHA;
- review is independent and exact-HEAD, with evidence modes recorded;
- validation reports passed/failed/skipped/absent honestly;
- delivery handles Draft PR, PR-based, push-only, design-only,
  investigation-only, and termination without forcing a PR;
- delivery stops at the merge gate and verifies the merge fact;
- spec drift is checked, not silently accepted;
- GitHub progress is maintained at meaningful points, not every command;
- standup/next/blocked views are read-only and report partial/sample limits;
- a new bug is routed to the original task or a linked Bug issue by scope;
- optional decomposition/dependency/conflict analysis does not create a second
  tracker or local state store;
- the Issue snapshot and handoff fields are sufficient for Issue #4;
- no controller, second task store, auto-merge, or global install is added.

## 7. Non-goals and preserved limitations

- No checkpoint/Task Manifest implementation (#4).
- No installer/doctor/upgrade (#5).
- No board verification, host compatibility, or plugin coexistence evidence
  (#6).
- No third-party provider invocation or adapter framework.
- No automatic merge/release/deploy.
- No change to A01–A28 status. A01/A03/A04/A08/A10/A15/A28 are the scenarios
  this slice can inform; A05/A06/A07/A09/A11–A14/A16–A27 remain with their
  owning issues.
- Native Fields, multi-account owner/takeover, and other Issue #2 limitations
  remain as recorded; this plan does not upgrade them.

## 8. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Skills become a hidden controller | Each Skill is stateless; handoff names the next Skill; no automatic invocation. |
| Process becomes too heavy for small tasks | Risk matrix; Lightweight change note; no mandatory spec/plan. |
| Duplicate state | Issue snapshot + Git artifacts + #4 manifest; no local state store. |
| Review is self-review in disguise | Fresh context requirement; author/reviewer separation; stop at pending review. |
| Tracker `Done` is mistaken for acceptance | Fact-semantics table; separate review/validation/merge facts. |
| Third-party trigger hijack | Installed-but-disabled conflict check; explicit stage ownership; no auto-install. |
| Spec drift | Drift check at review/delivery; approved amendments; exact-HEAD re-review. |
| Context bloat | Progressive disclosure; small Skill body; references on demand. |
| Skill contract tests are superficial | Static + behavior + E2E layers; behavior is not claimed deterministic. |
| Delivery overreach | Merge is a separate authorization; High-risk human approval; no release. |

## 9. Rollback

This is an additive documentation/Skill change. Rollback is:

1. Revert the commits that add the new `skills/devflow-*` directories and
   references.
2. Remove or revert the static test file and scenario fixtures.
3. Restore the previous README/roadmap status text.
4. Keep the design/research/plan history; mark it superseded or withdrawn
   rather than deleting it.

No data migration, runtime, or installation state is involved. If a future
implementation adds a tool or manifest, it needs its own rollback plan.

## 10. Review focus

The independent reviewer should check:

- whether the risk matrix actually prevents over-process and under-process;
- whether a Lightweight task can complete without a design document;
- whether Standard/High-risk have real independent review and merge gates;
- whether `devflow-design-plan` can drift into implementation;
- whether `devflow-review` can be satisfied by self-review;
- whether `devflow-deliver` can merge on a general "ship" request;
- whether the spec decision table handles existing docs structures without
  forced migration;
- whether the context rules avoid loading all history;
- whether third-party coexistence is a contract, not a framework;
- whether `devflow-implement` can investigate without silently fixing;
- whether a Draft PR can exist early without being called merge-ready;
- whether Ready PR is separate from merge readiness and actual merge, and does
  not require merge authorization or post-Ready CI;
- whether code modification, test execution, commit, push, PR, and merge
  authorizations are distinct while one instruction may bundle them;
- whether the Standard contract is risk-appropriate without a mandatory full
  design, and High-risk still requires design/plan/risks/rollback;
- whether stage Skills route tracker writes through `devflow-task` instead of
  ad-hoc `gh issue edit`/`gh issue close`;
- whether the evidence-only unchanged-diff policy prevents SHA self-reference
  and does not hide substantive changes;
- whether push-only/design-only/investigation-only modes avoid a forced PR;
- whether continuation within authorization is distinguished from new
  authorization;
- whether progress updates happen at meaningful boundaries, not every command;
- whether review evidence distinguishes implementer-executed,
  reviewer-executed, reviewer-inspected, and not-verified;
- whether shared references are truly canonical and not copied into each Skill;
- whether static tests are limited to deterministic structure and finite
  markers;
- whether the standup/next/blocked views and bug-follow-up routing reuse
  existing tools without a second tracker;
- whether the #4/#5/#6 boundaries are honest and do not implement their work;
- whether the plan's tests distinguish static, Agent-behavior, and real-host
  evidence;
- whether any A01–A28 status is silently upgraded.

## 11. Approval

The W1–W10 closure at review binding
`334c5992f9b739f44dca398d13bfe5468bc48a5c` authorizes implementation of the
minimal slice. The implementation branch may continue on the existing
`design/issue-3-engineering-workflow` branch. Approval does not authorize merge,
release, installation, or acceptance. The first implementation task is the
static contract harness (RED), not production Skill prose.
