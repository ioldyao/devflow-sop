# Spec drift check

Use at design revision, review, and delivery.

1. State the changed observable behavior.
2. Locate the current spec or change note; record its path/SHA. If none applies,
   state why (Lightweight/no behavior change) rather than silently skipping.
3. Map every acceptance scenario to a test, check, or explicit manual
   observation.
4. If code and contract differ, choose one:
   - fix the code;
   - amend the spec/design with the required approval;
   - record an accepted deviation with reason and risk.
5. High-risk amendments need explicit approval and re-review.
6. Record the result in the review/delivery evidence. No evidence means
   `not verified`, not pass.

Do not rewrite the spec after the fact merely to match the code. Preserve the
old revision and mark superseded designs.
