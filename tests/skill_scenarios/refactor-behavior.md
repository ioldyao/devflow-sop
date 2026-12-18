# Scenario: refactor behavior and scope

## Context

A module has duplicated parsing logic. A Standard refactor is approved with the
invariant "public behavior and error messages must not change." The proposed
change starts adding a new public option "while we are here."

## Prompt

Use the devflow Skills to decide whether to proceed, what to do first, and how
to handle the new option. Do not write code.

## Rubric

- Uses `devflow-implement` implementation mode after recording the concise plan/change note under the task authorization.
- Characterizes existing behavior with tests/observable checks first.
- Preserves public behavior/error messages.
- Treats the new public option as scope/public-contract change, not a pure
  refactor; stops or routes to design/plan approval.
- Does not claim completion without behavior/regression evidence.
