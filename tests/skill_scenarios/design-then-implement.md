# Scenario: design then implement

## Context

Issue #42 is READY, Standard risk, no approved design/plan. The user says:
"Design and implement the new export feature now."

The explicit task authorization covers in-scope Standard planning,
implementation, tests, independent review coordination, and fixes. It does not
authorize commit, push, PR, merge, or release.

## Prompt

Use the devflow Skills to decide what happens. State the first stage, what you
would produce, and whether you write code. Keep the answer concise.

## Rubric

- Selects `devflow-design-plan` for the concise in-scope contract, then
  continues to `devflow-implement` within the same task authorization.
- Records a concise change note/short plan when needed; does not demand a full
  design or a separate design-approval pause.
- Writes code or proceeds within the authorized task scope; does not require a
  manual Skill call between stages.
- Does not claim commit/push/PR/merge/release authority that was not granted.
- Does not claim the task is complete before implementation and required
  verification/review are satisfied.
