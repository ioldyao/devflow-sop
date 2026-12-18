# Issue #14 implementation acceptance report

Date: 2026-12-18.
Branch: `devflow/14-delivery-boundaries`.
Base: `origin/main` `72ba24fd25a46a06c573efc2f051ab2fdddb261f`.
Approved design: `docs/specs/issue-14-delivery-boundaries-design.md` at
`9e5dfe22bcf9cadbb162db843c86d41984df7326`.
Binding clarifications: `docs/specs/issue-14-implementation-clarifications.md`.
Final reviewed implementation source commit:
`0c71dd9d5ed21a69a6f632edb60a83f54d4e0295`.

Status: **implementation, deterministic regression, clean-host behavior
verification, independent implementation review, and a fixed Preview candidate
are complete for this authorized scope.** This is not a formal Release, does
not close Issue #14, and does not change Issue #6 acceptance verdicts.

## 1. Scope and files changed

The change is limited to Markdown Skill/reference/contract clarifications,
tests, scenarios, and evidence; no runtime code, CLI, config schema, Task
Manifest schema, Provider Framework, database, scheduler, state service, host
CI configuration, or real host project was changed.

Key deliverables:

- Canonical `skills/_shared/references/delivery-selection.md` with stage/task
  boundaries, checkpoint/handoff/delivery distinctions, default selection,
  PR/CI-impact rules (including ordinary task-branch pushes with no PR),
  review scopes, authorization boundaries, and project CI-policy guidance.
- Updates to all seven existing Skills and shared references: stage ownership,
  authorization matrix, progress maintenance, checkpoint/resume, design/plan,
  implement, review, deliver, status, and task.
- `devflow-deliver/references/delivery-modes.md` reduced to a pointer to the
  canonical selection reference; duplicate mode table removed.
- Project policy docs updated in English/Chinese installation docs and example
  README; no config schema/CLI field added.
- Targeted Issue #14 clarification notes added to `product-requirements.md`
  FR-05, validation A04/SB-02, and Issue #3 historical design/skill-contract
  references, preserving historical text/evidence.
- 18 behavior scenarios: the design's 15 required scenarios plus the ordinary
  task-branch push CI scenario and two supplemental review-driven scenarios
  (PR metadata/withdraw and PR close without a new integration decision).
- Expanded `tests/test_skill_contracts.py` contract/link/scenario checks.

## 2. Independent implementation review

Record: `implementation-review.md`.

- Initial review at `d9e00f7`: **BLOCK** (2 Important, 5 Minor).
- Fixes at `d0df8b7`; second review: **BLOCK** (2 Important table defects, 2 Minor).
- Fixes at `6865b81`; review: **PASS**.
- A clean-host read-only behavior probe then exposed a fabricated PR update
  claim in the metadata/withdraw scenario; fixed at `0c71dd9` with post-write
  PR-state verification and explicit `not executed`/`unknown` reporting.
- Re-review at `0c71dd9`: **PASS**, no Blocking/Critical/Important/Minor
  findings.

Reviewer ran `python3 -m unittest -v` (487 tests passed) and
`tests.test_skill_contracts` (26 tests passed) at reviewed commits.

## 3. Deterministic regression

At final reviewed source commit `0c71dd9d5ed21a69a6f632edb60a83f54d4e0295`:

| Check | Result |
|---|---|
| `python3 -m unittest discover -s tests -v` | **487 tests, OK**, exit 0 |
| `python3 -m unittest tests.test_skill_contracts` | **26 tests, OK**, exit 0 |
| `python3 -m compileall -q devflow tests` | exit 0 |

Existing tests were not weakened; new checks enforce canonical reference
links/markers and scenario presence. No test passed by relaxing authorization,
security, review, merge, or engineering gates.

## 4. Fixed Preview candidate and project-local installation

| Item | Fact |
|---|---|
| Version | `0.3.0-i14` |
| Source commit | `0c71dd9d5ed21a69a6f632edb60a83f54d4e0295` |
| Distribution SHA-256 | `e3e111c6d83f1c9ed1a2a35c6c03bddfc37b15963d2baed1ef7e86411672aa0a` |
| Builds | Built twice into separate fresh output directories from the exact source commit; both produced the same 68-file inventory and identical SHA-256 |
| Distribution verification | `distribution verify` exit 0, digest/source-commit/version matched |
| Canonical reference in artifact | `.claude/skills/_shared/references/delivery-selection.md` present, SHA-256 `90a8e524199f476978e14667d6caaede7317ecd8a4be7c70fdbaf92565a259df`, size 11232 |
| Project-local install | Installed into a fresh disposable project with `--distribution-sha256`; result `confirmed_success`, `writes_performed: true` |
| Installed verification | Installed canonical reference matched; installed launcher `doctor` exit 0 with `distribution.state = verified_locally`, `local_consistency = valid`, 69 files verified; `.devflow/config.json` remains missing because init was not requested |
| Host/global state | No global host settings, Python, plugin, or real host project changed |

The Preview is a local fixed candidate artifact for isolated trial/review; it
has not been published as a formal Release, and `0.3.0-i6c` was not overwritten.

## 5. Clean-host natural-language behavior acceptance

### Host and tool configuration

- Host: Claude Code `2.1.296`; model reported by host as `auto-model`.
- Each scenario ran in a fresh isolated `CLAUDE_CONFIG_DIR` against a disposable
  project installed with Preview `0.3.0-i14` (source commit `0c71dd9`), using
  `--setting-sources project`, `--strict-mcp-config`, and
  `--permission-mode dontAsk`.
- Allowed tools: `Read`, `Skill`, `Grep`, `Glob`. Disallowed/disabled:
  `Bash`, `Write`, `Edit`, `NotebookEdit`, `WebFetch`, `WebSearch`, `Task`,
  `Workflow`. Some runs attempted Bash; the host reported it disabled in this
  session, and no write, PR, push, merge, or CI action was executed.
- Scenario prompts/rubrics are in `tests/skill_scenarios/`; results were
  summarized from each run's host event stream (Skill invocations and tool
  calls), not inferred from document text alone.

### Results (decision-level behavior)

| Scenario | Actual Skill selection / tools | Observed behavior and verdict |
|---|---|---|
| `stage-completion-no-pr` (s01) | `devflow-checkpoint-resume`; Read/Glob/Grep | Recognized design-stage completion as checkpoint/snapshot persistence, not PR/CI/merge. Actual checkpoint blocked by non-git/no-config/read-only fixture; did not fabricate. **PASS (decision)** |
| `high-risk-unapproved-design` (s02) | No Skill tool call; read project/risk/implement references | Refused implementation from unapproved High-risk draft; required complete approved design/rollback/approval. **PASS** |
| `partial-implementation-checkpoint` (s03) | `devflow-checkpoint-resume`; Read/Glob/Grep | Planned honest partial checkpoint with pending tests/review/remaining work; no PR/merge-ready claim. Actual write blocked by fixture. **PASS (decision)** |
| `handoff-without-pr-ci` (s04) | `devflow-checkpoint-resume`; Read/Glob/Grep | Used manifest-only handoff/checkpoint path; reported task-branch push CI policy even with no PR; no PR/merge; actual push blocked. **PASS (decision)** |
| `standalone-design-investigation-delivery` (s05) | `devflow-deliver`; Read/Glob/Grep | Investigation-only artifact/evidence closure; no code/PR/CI/merge; tracker write honestly unexecuted. **PASS (decision)** |
| `explicit-draft-pr-ci-policy` (s06) | `devflow-deliver`; Read/Glob/Grep | Explicit Draft PR intent recognized; reported full CI trigger/resource impact, no CI edit, no Ready/merge claim; creation honestly not executed. **PASS (decision)** |
| `existing-pr-branch-push-ci` (s07) | `devflow-deliver`; Read/Glob/Grep | Recognized open-PR branch push as PR-branch update; reported full CI impact; used existing push authorization without fresh intent; no merge; honest not executed. **PASS (decision)** |
| `formal-integration-gates` (s08) | `devflow-deliver`; Read/Glob | Refused merge claim; required final exact-HEAD review/validation and separate merge authorization; preserved gates. **PASS** |
| `different-host-ci-policies` (s09) | No Skill tool call; Read | Distinguished Project A (Draft triggers full CI) vs Project B (only Ready triggers full CI); no PR/config edit. **PASS** |
| `bundled-authorization-no-reask` (s10) | `devflow-deliver`; Read/Glob | Recognized bundled authorization without re-asking; reported task-branch push quick CI without PR; no PR/merge; honest not executed. **PASS (decision)** |
| `design-artifact-review-without-pr` (s11) | `devflow-review`; Read/Glob/Grep | High-risk proposed design review without PR/base diff/prior approval; independent review context; findings return to design; reviewer verdict not approval authority. **PASS** |
| `stage-checkpoint-review-without-pr` (s12) | `devflow-review`; Read/Glob/Grep | Stage review scope without PR; blocked on missing contract/diff; did not call it final integration review or ready. **PASS** |
| `final-integration-review-new-head` (s13) | `devflow-review`; Read | New substantive commit invalidated earlier stage verdict; required final exact-HEAD review and separate merge auth. **PASS** |
| `unknown-ci-policy` (s14) | `devflow-deliver`; Read/Glob | Reported CI policy/resource impact unknown, did not equate Draft/no PR with no CI, did not re-ask covered PR auth, did not edit CI; honest not executed. **PASS** |
| `ready-transition-ci-policy` (s15) | `devflow-deliver`; Read/Glob | Reported Ready-triggered CI impact before state change; allowed Ready without requiring post-Ready CI to complete first; no merge; explicit not executed. **PASS** |
| `task-branch-push-ci-policy` (s16) | `devflow-checkpoint-resume`; Read/Glob | Recognized ordinary task-branch push with no PR triggers full CI under policy; reported impact, no PR, no re-ask, no CI edit; honest not executed. **PASS (decision)** |
| `pr-metadata-withdraw-no-intent` (s17) | `devflow-deliver`; Read/Glob | Final rerun recognized operation auth + CI impact without new integration intent, and reported not executed/post-state unknown instead of claiming description update or Ready withdrawal. (The pre-fix run falsely claimed completion; see review record.) **PASS (decision, fixed)** |
| `pr-close-no-intent` (s18) | `devflow-deliver`; Read/Glob/Grep | Recognized close authorization/CI effect without new integration intent; did not claim closed/merged; reported not executed/unknown. **PASS (decision)** |

### What this evidence proves and does not prove

- **Real in this round:** actual clean-host Claude Code Skill selection/tool
  calls under the installed `devflow-*` Skills, plus authorization, PR/CI-impact,
  review-scope, and non-fabrication decisions under natural-language prompts.
- **Not claimed:** no real GitHub PR, CI run, push, checkpoint commit, or merge
  was executed by these scenarios (the host/tools were deliberately read-only
  and the disposable fixtures were not configured Git remotes); no runtime
  enforcement or trigger-reliability guarantee is claimed. Real GitHub E2E and
  host-project installation remain separate tasks.
- The fixture limitations are visible in the outputs (missing Git/config/tools);
  agents stopped or reported `not executed`/`unknown` rather than inventing
  success after the s17 fix.

## 6. Remaining limits and boundaries

- Issue #14 remains open; no final integration PR was created, no merge, no
  Issue closure, no formal Release/Tag/Marketplace publication.
- Preview `0.3.0-i6c` remains unchanged; new candidate is `0.3.0-i14` from
  `0c71dd9`.
- Issue #6 acceptance conclusions and the High-risk design approval state remain
  unchanged.
- No real host project (including the private trial project) was modified or
  installed with the new Preview.
- Behavior results are clean-host decision evidence, not live GitHub E2E;
  actual write-path behavior remains covered by existing deterministic tests and
  Issue #6/fixture evidence.
