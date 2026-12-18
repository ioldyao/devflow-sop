# Plan template

Use the project's existing plan location. Do not force migration.

```markdown
# <Task> implementation plan

Status: RECORDED | APPROVED | SUPERSEDED (RECORDED is sufficient for in-scope Lightweight/Standard work; High-risk requires APPROVED)
Issue: #<N>
Risk: Lightweight | Standard | High-risk
Spec/design: <path> @ <sha>

## Goal

## Scope and non-goals

## Approach

## Acceptance criteria

- [ ] Observable criterion → verification

## Tasks

### Task 1 — <outcome>
Files:
- Create/modify: <paths>
- Tests: <paths>
Interfaces: <consumes/produces>
Steps:
- [ ] Confirm risk-appropriate verification (targeted/regression/specialized)
- [ ] Implement minimal change
- [ ] Run affected checks; record evidence
- [ ] Commit selected paths when authorized

## Verification

| Criterion | Command/procedure | Expected |
|---|---|---|

## Risks and rollback

## Review focus
```

- Each task has a verifiable deliverable; do not impose a fixed number of
  documents or a ceremonial RED/GREEN sequence.
- Do not use placeholders such as "handle edge cases" without a concrete check.
- For High-risk, include rollback and security/negative verification.
- The plan is execution strategy, not the behavior contract.
