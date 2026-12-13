# K1 — Duplicate already-satisfied semantics

Binding HEAD for the review: `d3f7bee80016af74e9ff9fbca8ef3ac14aed7f6a`  
Implementation SHA reviewed: `a71bd05db419d25dd6443f75b2776be2dcc91009`
K1 code SHA: `3db54360d081ce21d55b60160c61151ac530ffe8`

## Actual D10 facts

`update-duplicate-verified.json` (final reviewed revision) records:

- pre-read: issue #2 was already `Duplicate`, closed, with `duplicateOf` #3;
- the PATCH was attempted and returned HTTP 422;
- post-read: `status=Duplicate`, `state=closed`, and GraphQL
  `Issue.duplicateOf` verified #3;
- the tool reported `confirmed_success` with `status`, `state`, and
  `duplicate_reference` verified.

The 422 is retained in `evidence.errors` and `evidence.failed_operations`.
The final PATCH did **not** succeed; the target state was already satisfied and
the post-read confirmed it.

## K1 code change

`update_issue()` now adds `evidence.already_satisfied` when a definitely failed
operation's requested items are all verified by the post-read:

```json
{
  "operation": "patch",
  "items": ["status", "state", "duplicate_reference"],
  "reason": "target_state_already_satisfied"
}
```

A warning says the attempted write did not produce a new effect but the target
state was already satisfied. No fifth top-level outcome was added; the outcome
remains `confirmed_success` only because the post-read confirms the requested
state. The original HTTP rejection remains in evidence.

## Regression

`tests/test_writes.py::UpdateTests::test_already_satisfied_write_reports_no_new_effect`
simulates a 422 PATCH followed by a matching post-read and asserts:

- `confirmed_success`;
- `evidence.already_satisfied[0].operation == "patch"`;
- the 422 remains in `evidence.errors`;
- a warning is emitted.

This is a local regression at K1 code SHA `3db5436`. No new real write was performed for K1.
