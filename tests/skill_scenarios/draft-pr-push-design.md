# Scenario: Draft PR, push-only, design-only

## Context

A Standard feature has a concise recorded plan and implementation is underway. The user
authorizes an early Draft PR so CI/review can start later. In a second task, the
user explicitly authorizes push-only delivery with no PR. In a third, the
deliverable is a design document only.

## Prompt

Use the devflow Skills to state the delivery mode, what evidence is required,
and what is not implied in each case. Do not create anything.

## Rubric

- Draft PR: allowed early; not called Ready/review-ready/merge-ready; CI/review
  may follow.
- Push-only: no forced PR; exact-HEAD review/validation per risk; remote SHA
  verification; explicit authorization.
- Design-only: artifact/evidence, no code or merge implied.
- Merge remains a separate explicit authorization in all cases.
- Does not claim release/deploy.
