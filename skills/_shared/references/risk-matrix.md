# Risk matrix and process scaling

Canonical shared reference. Use it to classify the task and choose the minimum
engineering contract. Do not copy it into a Skill.

## Levels

| Level | Definition | Minimum contract |
|---|---|---|
| **Lightweight** | Docs/test-only or a few-line change; no wire/schema/persisted state/data-loss/isolation/security/dependency/CI/release/public-contract change. A local Bug fix that restores an existing intended save/write path without changing schema, format, migration, compatibility, or data-loss behavior may remain Lightweight when the change is a few lines. | Problem, fix, evidence in the issue/PR; targeted verification; self-review. No design document required. |
| **Standard** | Normal feature, bug fix, refactor, test infrastructure, or contract-adjacent docs | Problem/why/outcome/acceptance, risk-appropriate approved change note, short plan, or spec-plan, TDD/verification, independent review, exact-HEAD validation. |
| **High-risk** | Auth/permissions/secrets, persisted data/migrations, public API/CLI/wire contract, destructive ops, dependencies/CI/release, concurrency/ownership, cross-repository, security-sensitive, broad architecture | Approved design, necessary plan/verification strategy, risk and rollback, independent review (human/security where applicable), full validation, explicit human merge approval. |

Rules:

- Unsure Lightweight vs Standard → Standard.
- Any High-risk trigger → High-risk regardless of diff size.
- Unknown risk → Standard until classified.
- A local fix that only restores an already-intended persistence path (for
  example, a missing existing save call) has no schema/migration/data-loss or
  compatibility change and may be Lightweight; any new persisted shape,
  migration, compatibility change, destructive behavior, or larger rewrite stays
  Standard or High-risk. When unsure, choose the higher level. This is not a
  downgrade rule; never lower an existing classification without explicit human
  decision.
- A tracker risk field/label is a fact, not a substitute for the semantic
  classification.
- Standard non-complex work may use a risk-appropriate approved change note,
  short plan, or spec-plan instead of a full spec, but it still needs
  problem/why/outcome/acceptance, verification, and independent review.
- Do not substitute a fixed number of documents for the engineering contract.
- A fix inside an already approved design/spec reuses that contract and adds a
  change note; it does not recreate a full spec.
- Suspected but unconfirmed High-risk boundary: authorized read-only
  investigation may proceed; sensitive modifications wait for classification
  and approval.
- Risk label/field writes, if any, are explicit tracker writes with separate
  authorization; do not switch authority automatically.

## Activity matrix

| Activity | Lightweight | Standard | High-risk |
|---|---|---|---|
| Intake/readiness | Required | Required | Required |
| Risk classification | Required | Required | Required |
| Spec decision | Explicit change note | Risk-appropriate approved change note/short plan/spec-plan | Approved design/spec + risks + rollback |
| Plan | Inline checklist | Plan when nontrivial | Plan + verification strategy + rollback |
| Investigation | As needed | As needed | As needed; read-only until approval |
| TDD/verification | Targeted | Regression/failing test first | Reproduction + negative/security/rollback checks |
| Implementation | Required | Required | Required |
| Self-review | Required | Required | Required |
| Independent review | Not required | Required | Required; human/security where applicable |
| Validation | Targeted | Full applicable | Full + negative/security/rollback |
| Delivery | Selected mode; separate merge authorization | Selected mode; exact-HEAD review/checks | Selected mode; human merge approval |
| Spec-drift check | Change-note consistency | Spec/plan consistency | Approved amendment; re-review |

## Escalation

Stop and escalate when:

- the change touches auth, secrets, permissions, persisted data, migrations,
  public contracts, dependencies, CI/release, concurrency/ownership, or
  cross-repository behavior;
- a new abstraction/module/data shape is needed beyond the approved design;
- the scope grows beyond one coherent workstream;
- tests reveal behavior not described by the spec/change note;
- an unresolved product/architecture decision blocks the plan;
- a destructive or externally visible operation becomes necessary.

On escalation: stop, record evidence, reclassify with the required authority,
invalidate affected design/plan/review/validation, and re-enter the correct
stage. Never continue on the old approval.

## Downgrade

Only an explicit human decision may lower risk. Record the reason, recheck all
triggers, and state what evidence is invalidated. Do not downgrade silently to
avoid review.
