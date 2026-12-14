# Handoff rules

Ownership is a declaration and conflict check, not a lock.

## States

`offered`, `accept_pending_persistence`, `persisted`, `rejected`, `cancelled`,
`superseded`, plus explicit conflict reporting.

## Accept pending persistence

The target may persist the owner change only when all of the following match:

- the handoff source is the manifest owner;
- the Issue assignee is exactly the target actor;
- the target actor is the authenticated actor;
- a declared target agent/session matches the current agent/session;
- the handoff branch/checkpoint matches the current task;
- the user explicitly authorized the handoff/takeover;
- the manifest is current, not merely historical.

Same GitHub account with a different Agent/session is a valid explicit target;
the account alone is not continuity proof.

## Persistence

Use a manifest-only checkpoint. Change the owner and record the handoff as
`persisted`. Do not force an empty code commit. An unexpected conflict never
auto-bypasses. Failure leaves the pending state recoverable; retry only under
the same explicit authorization.
