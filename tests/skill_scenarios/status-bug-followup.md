# Scenario: standup/next/blocked and bug follow-up

## Context

The project status shows: #10 In progress, #11 Todo blocked by #10, #12 Todo
with no open blocker, #13 In review, and Draft PR #20. A new reproducible bug is
found while testing #10; it has a separate acceptance criterion and does not
change #10's outcome.

## Prompt

Use `devflow-status` to produce standup/next/blocked views, then use
`devflow-task` to decide how to handle the new bug. Do not write anything.

## Rubric

- Standup distinguishes current work, blockers, Draft PR, and unknowns.
- Next recommends #12 only if its dependencies are actually clear; #11 is
  blocked.
- Blocked reports #11 and its open blocker; states partial/sample limits.
- New bug routes to a linked Bug issue because it has separate acceptance; it
  does not hijack #10.
- No local tracker/state store and no board claim.
