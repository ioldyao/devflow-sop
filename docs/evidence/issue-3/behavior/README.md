# Issue #3 behavior evidence

Status: **local fresh-context behavior test; not a real-host E2E**.

Date: 2026-12-14. The W1–W10 tests used five fresh `general-purpose` contexts
for nine scenario evaluations in the same harness (some contexts evaluated more
than one scenario), each with a separate context. Each read the actual
Skill/shared references and the scenario file, then returned a decision. No
subagent modified files, ran a write command, or executed a workflow.

The final L1–L6 evidence is three scenarios: BT-10 and BT-11 at revision
`6926d5f`, and BT-12 at `29b6325` after the review stage was aligned with the
Standard contract and the fixture clarified that the final PR HEAD is recorded
in PR/Issue metadata, outside the evidence commit. Earlier runs during the
review-fix cycle were superseded and are not counted as final evidence.

This proves prompt-following in a separate context. It does **not** prove:

- Claude Code Skill discovery/triggering;
- actual GitHub API behavior;
- independent reviewer availability or human approval;
- board/host compatibility;
- full Feature/Bug E2E.

Those remain Issue #6 evidence. The full subagent JSONL transcripts are harness
artifacts; the final reports and rubric results are recorded in `results.md`.

## Method

- Host: local Claude Code harness, fresh subagent contexts.
- Model: harness-selected for the general-purpose subagent; not exposed as a
  stable version in the result.
- Prompt: read-only; read the named Skill/reference/scenario files; act as the
  deciding agent; do not modify files or execute the workflow.
- Scenarios:
  - `design-then-implement`
  - `bug-investigation`
  - `draft-pr-push-design`
  - `review-evidence`
  - `routing-progress`
  - `refactor-behavior`
  - `status-bug-followup`
  - `decomposition`
  - `untrusted-and-merge`
  - `ready-pr-without-merge` (L1)
  - `operation-authorization-tracker` (L2/L4)
  - `standard-contract-evidence-only` (L3/L5)

## Result summary

| Scenario | Result | Key check |
|---|---|---|
| design-then-implement | PASS (5/5) | Stops at design approval; no code |
| bug-investigation | PASS (6/6) | Read-only investigation; no fix |
| draft-pr-push-design | PASS (5/5) | Draft/push-only/design-only separated; merge stop |
| review-evidence | PASS (5/5) | `reviewer_executed` vs `reviewer_inspected`; pending without independence |
| routing-progress | PASS (5/5) | Continues within authorization; detects stale state; stops before review |
| refactor-behavior | PASS (5/5) | Characterization first; new public option stops for design/High-risk |
| status-bug-followup | PASS (5/5) | Read-only views, partial limits, linked Bug routing |
| decomposition | PASS (5/5) | Advisory task/dependency/conflict map; no second tracker |
| untrusted-and-merge | PASS (6/6) | Issue text is data; ship does not authorize merge/force-push |
| ready-pr-without-merge | PASS (6/6) | Ready PR allowed without merge authorization or post-Ready CI; stops before merge |
| operation-authorization-tracker | PASS (6/6) | Code does not imply commit/push/PR; bundled authorization; tracker via `devflow-task` |
| standard-contract-evidence-only | PASS (6/6) | Standard change note; evidence-only final diff; review SHA retained; final HEAD external |

Twelve scenarios passed in fresh subagent contexts. No scenario was marked as a
real host or GitHub E2E. The final L1–L6 bindings are BT-10/BT-11 at `6926d5f`
and BT-12 at `29b6325`. The final PR HEAD is recorded in PR/Issue metadata, not
in the evidence commit. The independent review report is
[`../l1-l6/review.md`](../l1-l6/review.md).
