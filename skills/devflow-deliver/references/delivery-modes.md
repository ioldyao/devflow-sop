# Delivery modes

| Mode | Use | Required evidence | Closure |
|---|---|---|---|
| Draft PR | Early visibility/CI/review surface during design or implementation | Task authorization; repository/base/head identity | None; return to work |
| PR-based | Normal integration | Exact-HEAD review/validation, required checks, separate merge authorization | Merge fact; authorized close |
| Push-only | Explicitly authorized delivery without a PR | Review/validation per risk; pushed SHA and remote verification | Explicit close only |
| Design-only | Deliver a design/spec/plan | Approved artifact and closure decision | Close/Done or remain open by decision |
| Investigation-only | Deliver diagnosis/evidence | Reproduction, root cause, risk re-evaluation, recommended next | Close/Done, Not planned, or follow-up |
| Not planned / Duplicate | Terminate without implementation | Reason; duplicate reference where applicable | Native termination status |

Rules:

- Draft PR does not imply Ready/review/merge readiness.
- "Ship" prepares delivery; merge needs a separate explicit authorization.
- High-risk merge needs human approval.
- No forced PR for push-only/design-only/investigation-only.
- No release/deploy implied by merge.
- No force-push or branch deletion without separate authorization.
