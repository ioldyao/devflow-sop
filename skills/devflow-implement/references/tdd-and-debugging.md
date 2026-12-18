# TDD and root-cause debugging

## Verification by risk

- **Lightweight:** targeted verification (existing test, focused command, or
  direct check) is sufficient; add a new test only when behavior needs
  regression proof.
- **Standard:** prefer a failing regression test when meaningful, then implement
  and run affected checks. If existing coverage already proves the behavior, or
  a formal RED/GREEN cycle adds no value, record the verification used instead
  of requiring a ceremonial test-first sequence.
- **High-risk:** retain reproduction, regression, and required
  negative/security/rollback verification.

TDD is a useful default for testable behavior, not a process ritual. A test that
passes before the implementation exists is a finding about the test; do not hide
a missing proof. Docs/config/generated/throwaway work still needs recorded
verification.

## Regression proof

For a bug fix that changes behavior:

- reproduce the original failure;
- add a regression test when feasible and meaningful; otherwise record the
  smallest reproducible check;
- fix the cause;
- show the regression proof passing and affected checks green.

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
Reuse valid evidence at the same revision/scope instead of repeating it. Never
claim a suite passed without the actual run.
