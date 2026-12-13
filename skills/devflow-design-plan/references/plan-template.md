# Plan template

Use the project's existing plan location. Do not force migration.

```markdown
# <Task> implementation plan

Status: DRAFT | APPROVED | SUPERSEDED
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
- [ ] Write/confirm test
- [ ] Verify RED
- [ ] Implement minimal change
- [ ] Verify GREEN
- [ ] Run affected checks
- [ ] Commit selected paths

## Verification

| Criterion | Command/procedure | Expected |
|---|---|---|

## Risks and rollback

## Review focus
```

- Each task has a testable deliverable.
- Do not use placeholders such as "handle edge cases" without a concrete check.
- For High-risk, include rollback and security/negative verification.
- The plan is execution strategy, not the behavior contract.
