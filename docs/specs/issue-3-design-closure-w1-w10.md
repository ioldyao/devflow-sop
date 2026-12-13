# Issue #3 — design closure for W1–W10

Status: **DESIGN CLOSURE for the W1–W10 review**. This document records the
dispositions and the approved scope. It does not change the v0.2 architecture,
the GitHub-native state authority, the authorization model, or the Issue
#2 tool contracts.

- Independent review binding HEAD: `334c5992f9b739f44dca398d13bfe5468bc48a5c`
- Design-closure commit: `b9cfe19` (W1–W10 docs; implementation follows in a
  separate commit)
- Base: `main` at `f29adf55113c54af242261fe222c01242d03796b`
- Draft PR: #9
- Branch: `design/issue-3-engineering-workflow`

## 1. Review disposition summary

| ID | Finding | Disposition |
|---|---|---|
| W1 | Bug investigation is blocked by a fix-oriented precondition | Add an explicit read-only **investigation/diagnosis mode** to `devflow-implement`; investigation authorization is not fix authorization; root cause re-enters risk/spec/plan approval before a fix. No new `devflow-debug` required. |
| W2 | PR/CI/review order is too linear | Allow an authorized **Draft PR** during design or implementation; distinguish Draft PR, Ready PR, review readiness, and merge readiness; a PR may be an evidence surface before checks/review complete. Final integration still requires exact-HEAD review/validation/checks and separate authorization. |
| W3 | Delivery is forced into PR/merge | Add explicit modes: PR-based, push-only, design-only, investigation-only, and `Not planned`/`Duplicate` termination. No forced PR; review/validation/authorization requirements are not lowered. Separate successful delivery from task termination. |
| W4 | Routing could become either manual-only or an implicit controller | Define **continuation within current authorization**: one Agent may complete additional stages only when the current request/permission covers them and preconditions hold. No persistent controller/scheduler/workflow engine. Stop on exhausted authorization, missing approval, required independent context, missing evidence, risk/scope change, or missing merge/release/deploy authorization. Do not require a manual Skill invocation for every stage. |
| W5 | Progress maintenance is not a stage output | Add a GitHub progress-maintenance contract using the Issue #2 tools: meaningful update points, required snapshot fields, and authorization rules. Do not write on every command. Issue #4 owns reliable checkpoint/manifest/resume. |
| W6 | Review/validation evidence is under-specified | Separate GitHub actor, implementer/reviewer role, fresh context, review revision, independence evidence, and human approval. Record implementer-executed validation, reviewer-executed validation, reviewer-inspected evidence, and not-executed/not-verified distinctly. Same account is not automatically independent or non-independent. Reading a report is not re-execution. |
| W7 | Risk requirements are inconsistent across artifacts | Use one risk matrix as the canonical source. Standard non-complex work may use a concise change note or plan but must meet the minimum contract. High-risk uncertainty permits investigation, not sensitive modification. Reuse an existing approved spec for a fix instead of recreating a full spec. Preserve escalation and explicit human downgrade. |
| W8 | Shared references could drift across Skills | Define one canonical shared reference set under `skills/_shared/references/`; each Skill links to it rather than maintaining copies. Issue #5 must install the `_shared` sibling with the Skills; if it is unavailable, the Skill stops. No installer/generator is implemented here. |
| W9 | Static tests could be mistaken for semantic proof | Limit static tests to deterministic structure and finite contract markers. Do not claim keyword checks prove trigger conflicts, authorization, independence, or spec drift. Do not globally scan for dangerous words; review/behavior tests own those risks. |
| W10 | Behavior scenarios are incomplete | Add Refactor, fresh-context routing, investigation-without-fix, early Draft PR, push-only/design-only, continuation-vs-authorization, progress maintenance, and stale-state scenarios. Keep full checkpoint/resume evidence with #4/#6. |

## 2. Accepted design decisions

The following eight decisions are accepted for this revision:

1. The first slice includes `devflow-deliver`.
2. Risk classification remains a semantic Skill judgment; no deterministic
   risk-rule engine is added.
3. This issue defines third-party coexistence contracts; #5/#6 implement actual
   host detection and evidence.
4. No Delta Spec parser is introduced.
5. Existing `docs/specs`, `docs/plans`, `docs/superpowers`, `openspec`, and
   other project structures are respected; no forced migration.
6. Review evidence uses GitHub PR reviews or the project's existing versioned
   evidence documents.
7. Issue closure depends on the actual delivery mode and explicit
   authorization; there is no default automatic close.
8. No Delivery Provider is added in this slice.

## 3. Approved scope

This closure approves the **design revision and the formal Skill
implementation** of:

- `devflow-design-plan`
- `devflow-implement` (including investigation/diagnosis mode)
- `devflow-review`
- `devflow-deliver`
- necessary stage handoff in `devflow-status` and `devflow-task`
- the minimal shared references
- small static contract tests
- Agent behavior scenarios and rubric
- documentation, progress, and evidence updates

It does not approve:

- merging PR #9;
- closing Issue #3;
- starting Issue #4/#5/#6;
- creating a test repository;
- real GitHub E2E write tests;
- installing or executing an unapproved third-party plugin;
- a central controller, second state store, or Provider framework;
- force-push, recovery-point deletion, or changes to other projects.

## 4. Architecture confirmation

The revision does not change:

- GitHub issue status as lifecycle authority;
- GitHub issue type/risk/labels/dependencies/sub-issues as native facts;
- Git as the home of specs/plans/evidence;
- Issue #4 as the owner of Task Manifest/checkpoint/resume;
- Issue #5 as the owner of installation/host adapters;
- Issue #6 as the owner of board/host/plugin/E2E acceptance;
- no automatic merge/release/deploy;
- no mandatory third-party pack;
- portable Agent Skills metadata only.

## 5. Consistency requirements

Before implementation is reported complete:

- the detailed design, Skill contracts, implementation plan, and acceptance
  plan agree on risk, delivery modes, routing, progress, evidence, and shared
  references;
- the six native stage Skills have unique stage ownership;
- every new Skill links to the canonical shared references;
- static tests cover only deterministic structure and finite markers;
- behavior scenarios cover W10 and record actual prompts/results;
- A01–A28 statuses remain unchanged;
- no real GitHub lifecycle/test-repository writes occur.

## 6. Approval record

The independent review at `334c5992f9b739f44dca398d13bfe5468bc48a5c`
accepted the overall direction and authorized this W1–W10 closure plus formal
Skill implementation if the closure does not introduce a new system, change
state authority, expand the authorization model, or change important
architecture. This closure records no such change.

The design-closure commit and its scope are recorded in the Issue #3 snapshot.
Formal implementation starts only after that separate commit.

The later L1–L6 integration revision is recorded separately in
[`issue-3-l1-l6-closure.md`](issue-3-l1-l6-closure.md). It does not change this
closure's architecture or authorization model.
