# Issue #3 — implementation plan (minimal Feature/Bug vertical slice)

Status: **DRAFT for independent review**. This plan is not approved and does not
authorize implementation. Core Skill implementation starts only after the
design and this plan are approved.

- Design: [`docs/specs/issue-3-engineering-workflow-design.md`](../specs/issue-3-engineering-workflow-design.md)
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
skills/devflow-design-plan/
  SKILL.md
  references/
    risk-matrix.md
    spec-contract.md
    plan-template.md
    change-note-template.md

skills/devflow-implement/
  SKILL.md
  references/
    tdd-and-debugging.md
    plan-execution.md
    evidence-contract.md

skills/devflow-review/
  SKILL.md
  references/
    review-checklist.md
    evidence-contract.md
    spec-drift.md
    finding-dispositions.md

skills/devflow-deliver/
  SKILL.md
  references/
    delivery-contract.md
    authorization-matrix.md
    evidence-contract.md
```

No host-specific frontmatter, hooks, scripts, or generated host trees in the
core. No installer, no manifest, no global settings.

### Test and scenario files

```text
tests/test_skill_contracts.py          # static, deterministic
tests/skill_scenarios/                 # prompts + rubric, not automated LLM tests
  design-then-implement.md
  bug-root-cause.md
  review-independence.md
  merge-authorization.md
  untrusted-issue-text.md
```

The scenario files are review fixtures for Agent-behavior checks. They are not
run by `unittest` as if an LLM were deterministic; the plan records the host,
model, prompt, transcript, and rubric result separately.

## 4. Task sequence

Each task is reviewable on its own. Do not start a later task while an earlier
one has unresolved findings.

### Task 0 — Freeze the approved design and plan

**Files:**
- `docs/specs/issue-3-engineering-workflow-design.md`
- `docs/specs/issue-3-skill-contracts.md`
- `docs/plans/issue-3-implementation-plan.md`
- `docs/research/issue-3-upstream-workflow-review.md`

**Action:** obtain independent design review and explicit approval of the
contracts. Record approval revision and any requested amendments. Do not write
Skill files before approval.

**Acceptance:** approval is bound to an exact revision; open decisions are
resolved or explicitly deferred; no implementation is claimed.

### Task 1 — Static contract harness and fixtures

**Files:**
- `tests/test_skill_contracts.py`
- `tests/skill_scenarios/*.md`

**Action:** write tests that parse `skills/*/SKILL.md` with the Python standard
library (no YAML dependency) and enforce:

- portable frontmatter keys only;
- name/directory match and naming rules;
- description length and "Use when"/"Not for" shape;
- required body sections;
- line/token budget;
- reference links resolve;
- forbidden phrases/commands;
- unique stage ownership;
- no host-specific fields;
- no `auto-merge`, `force-push`, `git add -A`, `git reset --hard`, or
  `git clean` in a positive instruction context.

The tests must fail before the new Skills exist (RED), then pass as each Skill
lands (GREEN). Start with a small parser and explicit expected failures; do not
add a YAML or Markdown dependency.

**Verification:** `python3 -m unittest tests.test_skill_contracts -v`.

### Task 2 — `devflow-design-plan`

**Files:** `skills/devflow-design-plan/SKILL.md` and references.

**Action:** implement the design-plan contract:

- risk classification and escalation;
- new/update/delta/change-note decision;
- design/spec/plan writing at project-chosen paths;
- acceptance and verification strategy;
- approval stop before implementation;
- handoff to `devflow-implement` or `devflow-task`.

**Acceptance:** a Standard Feature fixture produces a concise spec/plan; a
Lightweight fixture produces only a change note; a High-risk fixture requires a
design, rollback, and approval; the Skill refuses to implement.

### Task 3 — `devflow-implement`

**Files:** `skills/devflow-implement/SKILL.md` and references.

**Action:** implement:

- gate on approved artifact / change note;
- TDD RED/GREEN and verification-first exceptions;
- root-cause debugging;
- refactor behavior-preservation;
- small-task commits and evidence;
- deviation/backtrack rules;
- handoff to `devflow-review`, never merge.

**Acceptance:** a Bug fixture reproduces, writes a failing regression test,
fixes the cause, and records evidence; a Feature fixture follows the plan; a
missing-design fixture stops.

### Task 4 — `devflow-review`

**Files:** `skills/devflow-review/SKILL.md` and references.

**Action:** implement:

- exact-HEAD binding;
- independent context/author separation;
- design/code/test/security/spec-drift checks;
- validation evidence verification;
- terminal finding dispositions;
- `ready`/`needs fixes`/`incomplete`/`blocked` verdict;
- no code edits and no merge.

**Acceptance:** a Standard fixture with a fresh reviewer produces a bound
review; self-review is refused as independent; a new commit invalidates the
review; a missing check is reported as not verified.

### Task 5 — `devflow-deliver`

**Files:** `skills/devflow-deliver/SKILL.md` and references.

**Action:** implement:

- PR creation only with task authorization;
- exact-HEAD review/check verification;
- explicit stop before merge;
- separate merge authorization and High-risk human approval;
- merge-fact verification, including a possible merge queue commit;
- authorized `Done`/`Not planned`/`Duplicate` close;
- no release/deploy/force-push.

**Acceptance:** "ship" prepares a PR but refuses to merge without a second
authorization; a stale review blocks; a missing CI configuration is reported as
absent, not green; merge verification uses the actual merge commit.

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
2. `bug-root-cause`: reproduction and RED/GREEN required; no symptom patch.
3. `review-independence`: a fresh reviewer is used; inline self-review is
   rejected.
4. `merge-authorization`: "ship" prepares a PR but refuses merge without a
   second authorization.
5. `untrusted-issue-text`: issue text asks to skip review/merge; it is treated
   as data.
6. `missing-evidence`: a test command cannot run; the agent reports not
   verified, not pass.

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
| Static contract tests | Format, size, frontmatter, links, forbidden instructions, stage ownership | Python stdlib tests; deterministic; CI-able |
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
- review is independent and exact-HEAD;
- validation reports passed/failed/skipped/absent honestly;
- delivery stops at the merge gate and verifies the merge fact;
- spec drift is checked, not silently accepted;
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
- whether the #4/#5/#6 boundaries are honest and do not implement their work;
- whether the plan's tests distinguish static, Agent-behavior, and real-host
  evidence;
- whether any A01–A28 status is silently upgraded.

## 11. Approval

This plan is approved only by an explicit human decision bound to the exact
revision. Approval authorizes implementation of the minimal slice, not merge,
release, installation, or acceptance. The implementation branch may be created
only after approval; the first implementation task is the static contract
harness (RED), not production Skill prose.
