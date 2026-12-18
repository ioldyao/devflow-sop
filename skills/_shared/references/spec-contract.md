# Spec, design, plan, and change note contract

Canonical shared reference. Do not copy it into a Skill.

## Roles

| Artifact | Purpose | Authority | Lifetime |
|---|---|---|---|
| Spec | Observable behavior contract: what must be true, inputs/outputs, errors, constraints, acceptance scenarios | Current behavior at a Git revision | Durable |
| Design | Technical approach, boundaries, decisions, data flow, risks, rollback | Approved design for High-risk/decision changes; recorded concise design/plan for in-scope Standard work | Durable for the change |
| Plan | Ordered tasks, files, tests, verification, review focus | Execution plan derived from spec/design | Temporary |
| Change note | Problem/fix/evidence/behavior delta for Lightweight or existing-spec work | Issue/PR record | Temporary/historical |
| Evidence | Command output, review, checks, merge facts | Bound to exact SHA | Historical |

A spec is not a plan; a plan is not proof; a tracker status is not acceptance.

## When to write what

| Situation | Artifact |
|---|---|
| New capability or public contract | New spec |
| Existing capability behavior change | Update spec, or delta if the project uses deltas |
| Standard/non-complex inside an existing approved spec/design | Concise change note, short plan, or spec-plan when nontrivial; reuse the spec; no separate approval pause when covered by the task authorization |
| Lightweight docs/test-only or small local fix | Change note in issue/PR |
| Pure internal refactor with unchanged behavior | Change note; existing tests/spec are the contract |
| Bug with unknown root cause | Read-only investigation first; then change note/spec/plan as risk requires |

Do not force a full PRD/spec on Lightweight work. Do not force migration to
`docs/specs`, `openspec`, `docs/superpowers`, or another fixed directory.
Discover and respect the project's existing structure.

## Spec/design/plan boundaries

- Spec: what must be observably true.
- Design: how the change is structured.
- Plan: in what order, with which tests and verification.
- Change note: the lightweight delta/evidence link.

A plan may change without changing the spec. A spec-level change outside the
task authorization requires approval and invalidates dependent review/validation;
High-risk spec changes always require explicit approval. Standard in-scope
plans/change notes are recorded under the task authorization, not held for a
separate design-approval gate.

## Deviations

1. Stop and describe the conflict.
2. Decide plan-only vs spec/design-level.
3. Plan-only: record the deviation and rationale; continue within scope.
4. Spec/design-level: obtain approval, update the artifact, re-review and
   revalidate the exact HEAD.
5. Never silently rewrite the spec to match the code after the fact.

## Current vs historical

- Current spec/design is authoritative at the current revision.
- Superseded designs are marked `SUPERSEDED` with replacement/reason.
- Historical evidence keeps its SHA and result; a new commit makes it
  historical, not deleted.
- The v0.1/v0.2 history is preserved; do not rewrite it.

## Spec drift check

1. Identify changed observable behavior.
2. Locate current spec/change note (or state none applies).
3. Map acceptance scenarios to tests/checks/manual observations.
4. If code and contract differ: fix code, approve a spec amendment, or record
   an accepted deviation.
5. High-risk spec amendments need explicit approval.
6. No evidence = `not verified`, not pass.
