# Risk matrix and process scaling

Canonical shared reference. Use it to classify the task and choose the minimum
engineering contract. Do not copy it into a Skill.

## Operating principles

- **Agile delivery:** optimize the path from requirement to safe delivery. Do
  not maximize process rigor, document count, or review rounds.
- **KISS / YAGNI / DRY:** use the simplest sufficient design and process; do not
  build for imagined needs; keep one canonical rule, fact, or artifact instead
  of duplicating it.
- **Minimal necessary process:** scale planning, verification, review, and
  persistence to actual impact. Stop once the Definition of Done is met.
- **Native capabilities first:** use existing Skills, tools, Git, GitHub
  Issues/PRs/CI, and repository conventions before adding anything new.
- **Evidence reuse:** reuse valid results at the same revision, scope, baseline,
  and risk conditions; do not repeat checks for ceremony.
- **Automation first:** use existing deterministic commands, checks, and CI for
  mechanical facts instead of manual repetition.

These principles never weaken identity/permission/ownership checks, real
verification, High-risk approval, exact-HEAD integration gates, or separate
merge/release authorization.

## Levels

| Level | Definition (actual impact, not keyword alone) | Minimum contract |
|---|---|---|
| **Lightweight** | Docs/test-only or a small local change with bounded, reversible impact and no real security, authentication/permission, data-integrity, compatibility, isolation, destructive, or release exposure. A local Bug fix that restores an existing intended save/write path without changing schema, format, migration, compatibility, or data-loss behavior may remain Lightweight. | Problem, fix, and evidence on the selected surface; targeted verification; self-review. No design document or plan file. |
| **Standard** | Normal feature, bug fix, refactor, test infrastructure, or bounded/reversible API, CLI, docs, dependency, or CI adjustment. Actual impact is understood and moderate. | Concise change note or short plan when nontrivial; risk-appropriate regression/affected verification; independent review at exact HEAD; exact-HEAD validation. In-scope planning, implementation, tests, review, and fixes proceed under the explicit task authorization without a separate design-approval pause. |
| **High-risk** | The change actually affects authentication/authorization, secrets, permissions, security boundaries, persisted data/schema/migrations or data integrity/loss, destructive or irreversible operations, incompatible public API/CLI/wire/protocol behavior or material compatibility risk, concurrency/ownership correctness, cross-repository trust boundaries, broad shared architecture/safety isolation, or actual release/publish/deploy or supply-chain security behavior. | Approved design; necessary plan and verification strategy; risks and rollback; independent review (human/security where applicable); risk-appropriate negative/security/rollback verification; explicit human merge approval. |

Rules:

- Unsure Lightweight vs Standard → Standard.
- Broad categories such as API, CLI, dependency, or CI are **assessment
  signals**, not automatic High-risk triggers. Classify by actual impact,
  security, compatibility, reversibility, data integrity, and blast radius;
  record why the level was chosen.
- If a sensitive High-risk boundary is suspected but unconfirmed, allow
  read-only investigation only; sensitive modifications wait for classification
  and approval. Unknown risk defaults to Standard until classified; unclear
  High-risk impact is handled as High-risk until clarified.
- A local fix that only restores an already-intended persistence path (for
  example, a missing existing save call) has no schema/migration/data-loss or
  compatibility change and may be Lightweight; any new persisted shape,
  migration, compatibility change, destructive behavior, or larger rewrite stays
  Standard or High-risk.
- A tracker risk field/label is a fact, not a substitute for the semantic
  classification.
- Standard non-complex work uses a concise change note, short plan, or
  spec-plan instead of a full spec when nontrivial; it still records
  problem/why/outcome/acceptance and verification, and keeps independent review
  and exact-HEAD validation. The record is not a separate approval gate when the
  task authorization already covers it.
- Do not substitute a fixed number of documents for the engineering contract.
- A fix inside an already approved design/spec reuses that contract and adds a
  change note; it does not recreate a full spec.
- A design/spec/acceptance-level change outside the task authorization, a
  High-risk decision, or a new product/architecture decision stops for explicit
  approval. Ordinary in-scope Lightweight/Standard planning does not.
- Risk label/field writes, if any, are explicit tracker writes with separate
  authorization; do not switch authority automatically.

## Activity matrix

| Activity | Lightweight | Standard | High-risk |
|---|---|---|---|
| Intake/readiness | Required | Required | Required |
| Risk classification | Impact-based | Impact-based | Impact-based + security/data review |
| Spec decision | Explicit change note | Concise change note/short plan/spec-plan when nontrivial; reuse existing spec | Approved design/spec + risks + rollback |
| Plan | Inline checklist | Short plan when nontrivial | Plan + verification strategy + rollback |
| Investigation | As needed | As needed | As needed; read-only until approval |
| Verification | Targeted | Failing regression test when meaningful; affected checks | Reproduction + negative/security/rollback checks |
| Implementation | Required | Required | Required |
| Self-review | Required | Required | Required |
| Independent review | Not required | Required at exact HEAD; design/stage reviews on demand | Required; human/security where applicable |
| Validation | Targeted | Risk-appropriate applicable evidence | Specialized full applicable evidence |
| Delivery | Selected mode; separate merge authorization | Selected mode; exact-HEAD review/checks | Selected mode; human merge approval |
| Spec-drift check | Change-note consistency | Spec/plan consistency | Approved amendment; re-review affected scope |

## Validation dimensions and layered CI

Verification strategy considers three independent dimensions:

- **Risk-based:** actual impact and risk determine verification depth and required
  approvals (this matrix).
- **Affected-based:** direct changes, transitive dependencies, and business
  impact determine verification scope; prefer necessary affected-scope tests,
  incremental builds, and valid evidence reuse.
- **Stage-based:** development/local validation, PR/affected CI, integration CI,
  release validation, and scheduled/nightly regression are distinct timing
  contexts. Typical host layers include **Local Validation**,
  **Fast/Affected PR CI**, **Integration CI**, **Release Validation**, and
  **Nightly Regression**; a host may use some or all of these layers and does
  not have to adopt a fixed five-layer pipeline. DevFlow SOP does not force a
  fixed pipeline.

Rules:

- **Exact-HEAD validation** means evidence is bound to the exact revision; it
  does not require full-suite validation on every event.
- Prefer necessary affected-scope tests, incremental builds, and valid evidence
  reuse. Do not run full remote CI mechanically for every commit, checkpoint,
  handoff, review, or stage change.
- High-risk changes must complete their required specialized verification
  before the required delivery gate; never defer required pre-merge safety
  checks.
- If impact scope cannot be determined reliably, conservatively expand the
  verification scope and fall back to full validation when needed.
- Distinguish **Passed**, **Failed**, **Not applicable**, **Not executed**,
  **Cancelled**, **Stale**, and **Unknown**. A skipped or unexecuted check is
  not Passed.
- Identify and use the host project's existing dependency analysis, incremental
  build, task orchestration, and CI/CD capabilities. Moonrepo, Nx, Cargo, pnpm,
  and similar tools are optional host choices, never mandatory DevFlow SOP
  dependencies.
- Do not build a dependency graph or affected-analysis engine, build system,
  runner scheduler, or CI/CD platform inside DevFlow SOP.
- Preserve host required checks, risk approvals, merge authorization, release
  authorization, and exact-HEAD integration gates.

## Definition of Done and Stop When Done

A task is done for its selected delivery mode when:

- its acceptance criteria are satisfied, or an explicit accepted deviation is
  recorded;
- risk-appropriate verification is complete at the relevant revision and
  recorded honestly;
- required independent review is complete for Standard/High-risk, using valid
  same-HEAD evidence reuse where the evidence contract allows it;
- if integrating or merging, exact-HEAD validation, required checks, repository
  policy, and the separate merge authorization are satisfied;
- if closing, the delivery/closure decision is explicit and recorded.

**Stop when done.** Do not add further review rounds, documents, tests,
manifests, or reports just because a stage or role changed. Non-blocking
improvements become follow-up Issues; do not start additional acceptance
rounds voluntarily. Continue only for a material correctness/safety/acceptance
gap, new risk or scope, or a missing required gate.

## Escalation

Stop and escalate when:

- the change actually creates auth, secret, permission, security, persisted
  data/migration/data-loss, destructive/irreversible, incompatible public
  contract, concurrency/ownership, cross-repository, release/publish/deploy, or
  supply-chain risk;
- a new abstraction/module/data shape is needed beyond the approved design;
- the scope grows beyond one coherent workstream;
- tests reveal behavior not described by the spec/change note;
- an unresolved product/architecture decision blocks the plan;
- a destructive or externally visible operation becomes necessary.

On escalation: stop, record evidence, reclassify with the required authority,
invalidate affected design/plan/review/validation, and re-enter the correct
stage. Never continue on the old approval. A broad keyword alone is not an
escalation; explain the actual impact.

## Downgrade

Only an explicit human decision may lower risk. Record the reason, recheck all
triggers, and state what evidence is invalidated. Do not downgrade silently to
avoid review.
