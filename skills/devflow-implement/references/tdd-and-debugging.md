# TDD and root-cause debugging

## TDD

For behavior changes:

1. Write one minimal test for the behavior.
2. Run it and confirm RED for the expected reason.
3. Write the minimal implementation.
4. Run it and confirm GREEN; run affected tests.
5. Refactor while green.

A test that passes before the implementation exists is a finding about the
test. Do not keep implementation written before the test. Exceptions
(docs/config/generated/throwaway spike) require explicit human agreement and
still need recorded verification.

## Regression proof

For a bug fix:

- reproduce the original failure;
- add a regression test that fails before the fix;
- fix the cause;
- show the regression test passing and the affected suite green.

## Root-cause debugging

1. Read the complete error/output; reproduce.
2. Check recent changes and environment.
3. At each component boundary, record input/output/state evidence.
4. Trace the bad value upstream to its source.
5. Form one hypothesis; test it.
6. Fix the cause, not the symptom.
7. After repeated failed fixes, stop and question the design/assumptions.

## Evidence

Record command, exit code, output summary, SHA, and environment when material.
Distinguish pre-existing/environmental failures from change-caused failures.
Never claim a suite passed without the actual run.
