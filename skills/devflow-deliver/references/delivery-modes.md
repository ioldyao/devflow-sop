# Delivery modes and readiness states

| Mode/state | Use | Required evidence | Not implied |
|---|---|---|---|
| Draft PR | Early visibility/CI/review surface during design or implementation | Task PR authorization; repository/base/head identity | Ready/review readiness, merge readiness, CI green, merge authorization |
| Ready PR / review surface | Author requests review | Explicit Ready-PR authorization; identity; current summary; known blocking facts; review/CI may still be pending | Review approval, merge readiness, merge authorization |
| Merge readiness | Before actual integration | Exact-HEAD review/validation; required checks pass/absent; repository policy; risk approvals; separate merge authorization | Automatic merge, release/deploy |
| Actual merge | Integration | The same explicit merge authorization; repository policy; High-risk human approval; no second confirmation | Release/deploy, engineering acceptance |
| Push-only | Explicitly authorized delivery without a PR | Review/validation per risk; pushed SHA and remote verification | PR, merge, release |
| Design-only | Deliver a design/spec/plan | Approved artifact and closure decision | Code, merge |
| Investigation-only | Deliver diagnosis/evidence | Reproduction, root cause, risk re-evaluation, recommended next | Fix, merge |
| Not planned / Duplicate | Terminate without implementation | Reason; duplicate reference where applicable | Implementation |

Rules:

- Draft PR does not imply Ready/review/merge readiness.
- Ready PR does not require merge authorization or completion of CI that only
  starts after Ready. It is not review approval or merge readiness.
- Merge readiness and actual merge are separate from Ready PR. One explicit
  merge authorization covers both; do not ask for a second confirmation.
- "Ship" prepares delivery; merge needs a separate explicit authorization.
- High-risk merge needs human approval.
- Evidence-only commits may use the limited final-diff policy; substantive
  changes require re-review.
- No forced PR for push-only/design-only/investigation-only.
- No release/deploy implied by merge.
- No force-push or branch deletion without separate authorization.
- Tracker snapshot/lifecycle/close writes route through `devflow-task`.
