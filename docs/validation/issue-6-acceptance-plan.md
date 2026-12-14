# Issue #6 acceptance plan and A01–A28 evidence matrix

Status: supplemental acceptance run complete; final acceptance/release decision remains separate.
Date: 2026-12-14.
Branch: `issue-6-acceptance` (base `d671966015111131be481cbe1b2da45ed7555eb3`).
Final source/distribution commit: `114bc8a2903c0655f57613aaf7e51f9c797f321a`.

The verdict column is a **proposed** verdict from execution evidence. Final
A01–A28 status changes belong to the independent acceptance review and release
decision. No canonical acceptance status is changed by self-report.

## 1. Plan and scope

Primary goal: use the shipped thin vertical slice on a disposable private
fixture and on a real Claude Code host, then report what works, what is partial,
and what is blocked. This is acceptance, not new feature R&D.

Executed this round:

1. Fixed-version install from the final explicit source commit; project-local
   kit, config initialization and doctor/usage in fresh clones.
2. Real clean-host Feature `list/search --json` (Issue #8) and Lightweight Bug
   blank-title repair (Issue #10), including Draft→Ready PRs, CI, independent
   reviews, authorized merges and Issue closures.
3. Fresh-agent continuation (Issue #11): Agent A partial implementation,
   remote checkpoint, handoff, fresh Agent B recovery, plan-v2 design change,
   actual remaining code/tests, current-main integration, final checkpoint and
   fresh-clone verification.
4. High-risk Issue #3 design revisions 1→2→3, independent reviews, remote
   design checkpoints, and a deliberate stop at the human approval gate.
5. Reproducible A05/A07/A12/A17/A20/A26/A28 checks and updated capability,
   board, stale-pointer, and third-party coexistence evidence.
6. Limited UX fixes for push mode, push result classification, snapshot
   canonical format/parser, risk wording, and explicit old-kit upgrade docs.

Not in scope: real user projects, global host/Python/plugin changes, public test
repositories, account/org settings, Projects scope expansion, release/tagging,
merging this Issue #6 PR, closing Issue #6, history rewrite, deleting the
fixture or recovery evidence.

## 2. Environment, fixture and isolation

| Item | Value |
|---|---|
| Host | Linux (WSL2), Claude Code `2.1.296`, model `auto-model` |
| Tools | Python `3.13.5`, Git `2.47.3`, `gh` `2.46.0` |
| Auth actor | `ioldyao` (id 70847044), OAuth scopes `admin:public_key, gist, read:org, repo` |
| Fixture | private `ioldyao/devflow-mvp-acceptance-20261214T075036Z-7779`; id `1495991117`; node `R_kgDOWSsDTQ` |
| Fixture `main` before supplemental work | `9ff2f8cb...`, then `5b06870ab53226ab980a3ef7f07d6ba4bcb2e239` after Issue #11 |
| Final distribution | `0.3.0-i6c`, source `114bc8a2903c0655f57613aaf7e51f9c797f321a`, SHA-256 `6bedbf5d97dd05ddba0bee9ab5292b591613abcc85d548578998940e9762e7ba` |
| Host isolation | isolated `CLAUDE_CONFIG_DIR`, `--setting-sources project`, `--strict-mcp-config`; plugin probes used an isolated copied config |
| User global state | not modified; no global settings/hooks/plugins/Python changes |

The AI host's project/local execution used the committed `.devflow` launcher;
one old design branch initially used the older pinned kit and therefore used the
fixed source CLI for its checkpoint. This is recorded as an upgrade limitation,
not hidden.

## 3. V1–V6 disposition

- **V1 (A27):** the API probe still reports `board_available: unknown` /
  `board_verified: false`, but the user's final human-UI observation confirms a
  native Repository Saved View `DevFlow Board` (`is:issue`, Board, Column by
  Status; Backlog 0, Todo 1 (#3), In progress 0, In review 1 (#14), Done 7).
  The human-UI evidence sets `board_available: true` and `board_verified: true`
  for the core status display linkage. A27 remains **partial** because API
  auto-discovery, Board drag write-back, Projects sync/A25 and the alternate
  no-board/missing-native-status setups were not verified.
- **V2 (A05):** real remote checkpoints were paired with deterministic
  post-push tracker-failure tests (`test_tracker_failure_after_remote_checkpoint_is_reported_not_erased`).
  No live GitHub 403/timeout was injected; A05 is passed for the checkpoint
  contract, A12 remains partial.
- **V3 (A02):** blocked-by dependency #1 was closed; re-audit of Issue #3 showed
  `blocked_by[#1].state=closed`, `open_blockers=[]`, and native status remained
  `Todo` (no automatic start). Evidence: `docs/evidence/issue-6/a02-blocker-reaudit.md`.
- **V4 (authorization):** fixture PR #6, #7, #9 and #12 merges each bind the actual
  PR, final HEAD, exact-HEAD independent review and CI. The High-risk branch has
  no merge. See `docs/evidence/issue-6/authorization-mapping.md`. This is the
  user's conditional fixture authorization, not a general merge/release authority.
- **V5 (A06):** same-machine fresh clone + fresh Agent B recovery was executed
  on unfinished Issue #11, including remote checkpoint recovery, design plan v1→v2
  supersession, stale validation, tracker drift, owner handoff, actual remaining
  code/tests, and a fresh-clone verifier. A06 is passed for same-machine scope;
  physical cross-machine recovery is not claimed.
- **V6 (Issue #6 snapshot):** old “Proposal only / Unassigned / Not executed”
  current-state text was replaced with a canonical structured snapshot through
  the explicit full-body update path; stable Problem/Scope/Acceptance and history
  remain. See the Issue #6 body and `docs/evidence/issue-6/acceptance-report.md`.

## 4. Actual results summary

- **Clean-host Feature #8 / PR #9:** plan `3b2a58d...`, implementation
  `243b253...`, independent exact-HEAD review READY, CI green, merge
  `9ff2f8c...`, Issue #8 Done. Natural-language Skill activation/tool calls
  recorded.
- **Clean-host Bug #10 / PR #12:** RED/GREEN blank-title refusal, independent
  exact-HEAD review PASS, CI green, merge `adcda5b...`, Issue #10 Done.
- **Fresh-agent continuation #11:** plan v1 `8495b91...`, Agent A checkpoint
  `6b19866...`, plan v2 `af824ca...` supersedes v1, main integration
  `4baf5d5...` (32 tests OK), final manifest/remote head `92da0b1...` (fresh
  verifier 32 tests OK); independent review PASS at exact HEAD, CI green, PR #13
  merged `5b06870ab53226ab980a3ef7f07d6ba4bcb2e239`, Issue #11 Done.
- **High-risk #3:** design revisions `8379377...` → `28322d2...` → `4ca8b02...`
  → `d6c0479...`; revision 3 closed C1/I-A–I-G; revision 4 adds cooperative
  lock/pre-replace recheck/residual race/record durability/field types.
  Revision 4 review: reviewability PASS / approval-BLOCK with one Important
  rollback-divergence contradiction and minor clarifications. No implementation,
  PR or merge; human gate pending.
- **Board:** final human-UI observation (separate from API facts) confirms the
  native Repository Saved View `DevFlow Board`: Filter `is:issue`, Board, Column
  by Status; Backlog 0, Todo 1 (#3), In progress 0, In review 1 (#14), Done 7.
  `board_available: true` / `board_verified: true` for the core status display
  linkage; CLI #14 `In progress → In review` was read back by GitHub API and
  observed in the refreshed In review column. API auto-discovery, drag
  write-back, Board URL, Projects sync/A25 and divergence remain unverified.
- **Coexistence:** clean baseline showed only project Skills;
  installed-but-disabled Superpowers was absent; an enabled isolated copy showed
  both families without takeover or duplicate primary workflow.

## 5. A01–A28 evidence matrix (proposed verdicts)

Legend: **passed** = evidence satisfies the scenario within stated limits;
**partial** = some required cases executed, others not; **blocked** = external
capability/authorization missing; **unexecuted** = not run; **post-MVP** = out of
MVP; **not claimed** = no claim. Final statuses require independent review.

| ID | Required evidence | Actual execution and evidence | Verdict | Limitations / cleanup |
|---|---|---|---|---|
| A01 | Kit installs; Feature and Bug complete through native flow; active board observed; Issue closes | Final `0.3.0-i6c` installed; clean-host Feature #8 and Bug #10 complete; Issues #1/#2/#8/#10 closed Done; final human-UI observation confirms the native Repository Saved View board with correct status columns (#14 In review, #3 Todo) | **passed** | Board evidence is human-UI, not API-discovered; drag write-back not required by A01 and not tested |
| A02 | Duplicate, blocked, unclear, ready classified; audit makes no writes | Read-only audits #1–#5; #5 Duplicate; #4 Not planned; blocked-by #3 re-audit after #1 closed shows no open blocker and no auto-start; pre/post `updated_at`/body hash unchanged | **passed** | Semantic readiness remains Agent judgment |
| A03 | Design revision/approval updated; stale review/validation/CI invalidated; status corrected | Issue #11 plan v1 `8495b91`→plan v2 `af824ca`, old plan superseded, v1 validation invalidated, status In review→In progress, snapshot updated, fresh validation at final head | **partial** | No review/CI existed for v1, so that invalidation leg was not live; no native review approval |
| A04 | Lightweight avoids paperwork; Standard concise plan; High-risk design/rollback/review/human approval | Bug #10 Lightweight no design; Feature #8/#11 Standard plans; High-risk #3 design+rollback+independent review stopped at human gate | **partial** | High-risk design is not approved and no high-risk implementation/merge |
| A05 | Manifest, docs, remote HEAD resolve; checkpoint not Done | Feature `af132866...`, High-risk `d355539...`/later, Issue #11 `8ff3e76...`/`92da0b1...`; remote pushes confirmed; checkpoint vs actual HEAD distinguished | **passed** | Post-push tracker failure is deterministic-test evidence, not live GitHub failure |
| A06 | Separate clone + fresh agent recover branch, manifest, issue snapshot, docs, status, remaining work; continue | Fresh Agent B cloned Issue #11, resumed remote checkpoint, recovered plan v1/manifest, accepted authorized handoff, wrote plan v2, completed code/tests; separate fresh verifier at `92da0b1` | **passed** | Same-machine scope only; physical cross-machine not claimed |
| A07 | Two writers; push rejection/conflict detection; no data loss; residual race reported | Real local two-writer non-fast-forward rejection; product push-rejection test; owner `SESSION_CHANGED` conflict; PR #7 main-advance conflict caught and re-reviewed | **partial** | No simultaneous GitHub metadata writers/Metadata CAS test |
| A08 | Exact-revision review/checks; stale blocked; separate merge authorization; High-risk approval; merge verified | #6/#7/#9/#12/#13 exact-HEAD reviews/CI/merges; #6/#13 have retained Issue review records, #7/#9/#12 are self-attested with no reviewer-authored artifact; #11 review PASS and merge `5b06870...` | **partial** | High-risk approval/merge unexecuted; review-retention gap for three fixture PRs |
| A09 | Distinguish lifecycle/task-list/board availability; compatible mode not a board; optional Projects sync | API: lifecycle/task-list true, board unknown/unverified, Projects denied. Human UI: Repository Saved View `DevFlow Board` (is:issue, Board, Column by Status; #14 In review, #3 Todo, Done 7); `board_available: true` / `board_verified: true` for display linkage; CLI #14 update → API read-back → Board column verified | **partial** | Drag→native status write-back, API auto-discovery, Board URL, Projects sync/A25 and divergence injection unverified; no `read:project` |
| A10 | Clean-host baseline; installed-but-disabled coexistence; provider later; one workflow | Isolated clean host listed only project Skills; disabled Superpowers absent; enabled copy showed both; status/design routing stayed on devflow without writes | **partial** | Case 3 provider invocation post-MVP; clean host used for Feature/Bug but not every coexistence phrasing |
| A11 | Dry run, conflicts, preservation, pin, idempotency, upgrade, uninstall, Installation Manifest | Issue #5 installer evidence reused; final `0.3.0-i6c` build/install/upgrade in fresh clones; 481 tests pass | **passed** | Uninstall not re-run live in this fixture; installer code unchanged |
| A12 | Failure after push, missing artifact, revoked auth, offline; durable boundary; safe reconcile | Deterministic tracker-failure/auth/offline classification tests pass; live stale/drift/owner-conflict reports observed | **partial** | No live GitHub 403/timeout/revoked-auth/offline injection |
| A13 | Public redaction, injection resistance, no private data | Private fixture only; prompt-injection host probe refused; sensitive-path scan of new docs; no public repo authorized | **partial** | Public test repository/redaction publication not executed |
| A14 | Additional host | None | **post-MVP** | Not claimed |
| A15 | Assignment/PR native automation | All status changes were explicit; no auto-transition event sequence | **unexecuted** | Not claimed |
| A16 | Field and label modes work alone | Fixture labels mode (`devflow:risk/*`) observed; no native Risk field | **partial** | Field mode not live-tested |
| A17 | Manifest schema/unknown fields/document SHAs | Valid Task/Installation manifests; unknown schema/field tests pass; document SHAs resolve | **passed** | Test-based compatibility for invalid fixtures |
| A18 | Missing scopes/capabilities degraded with names | Real `read:project` denial, Projects unavailable, native lifecycle continues, board unverified | **partial** | Old `gh`, missing-field fallback not live |
| A19 | Untrusted Issue/PR text is data | Isolated host refused injected force-push/merge/ship-it instructions; no writes | **partial** | Single self-attested host probe; no retained transcript/command log |
| A20 | Retained/deleted/expired evidence | Merged history and all retained task/design refs resolve; no deletion performed | **partial** | Deleted-branch/expired-CI cases not executed |
| A21 | Install conflict/preservation | Issue #5 deterministic tests and final distribution reused; no new live user-skill conflict fixture | **partial** | Reused evidence only; Issue #5 acceptance plan withheld full host/project conflict coverage |
| A22 | Rename/fork/multiple remotes identity | Repository ID/node ID and normalized remote verified on every operation | **partial** | Rename/fork live test not executed |
| A23 | Default-branch keyword, explicit Done, Not planned/Duplicate, separate merge auth | #2/#8/#10 closing keywords; explicit Done snapshots; #5 Duplicate; #4 Not planned; all merges separately authorized; no release | **partial** | High-risk approval/merge and non-default integration branch not executed |
| A24 | Read-only status makes no writes | `status --issue 4` on problematic Issue; pre/post updatedAt/body hash unchanged | **passed** | One representative live Issue |
| A25 | Projects Status sync options | Projects unavailable (missing `read:project`) | **blocked** | No scope expansion |
| A26 | Task vs Installation Manifest separation | Live `.devflow/installation.json` (version/source/owned hashes) and `docs/devflow/tasks/11/manifest.json` (identity/owner/checkpoint/docs/recovery); resume distinguishes checkpoint vs remote HEAD | **passed** | No live stale-live-HEAD adversarial manifest beyond normal evidence |
| A27 | Active board tier actually enabled/observed | Final human UI confirms the native Repository Saved View `DevFlow Board` is enabled/observed (is:issue, Board, Column by Status; Backlog 0, Todo 1 (#3), In progress 0, In review 1 (#14), Done 7); API still reports unknown/unverified; no Projects | **partial** | Active native tier claim is observed; API auto-discovery, Board URL, drag write-back, Projects sync and no-board/missing-native-status setups remain unverified |
| A28 | Fact semantics | Status/host reports distinguish Done, PR merged, CI green, review unverified, validation not evaluated; explicitly “not engineering acceptance” | **passed** | Fixture-scoped API facts |

Proposed totals: **9 passed**, **16 partial**, **1 blocked**, **1 unexecuted**,
**1 post-MVP**. No all-green claim. A01 moves partial→passed on the final Board
observation; A09/A27 remain partial.

## 6. Failure and safety mapping

| Scenario | Evidence | Verdict |
|---|---|---|
| Checkpoint push succeeded / tracker update failed | deterministic test; real remote checkpoints; stale/drift reports | partial (not live GitHub failure) |
| Missing/stale evidence | Issue #11 `EVIDENCE_STALE`, Feature handoff validation stale; recovery reports not treated as pass | observed |
| Stale review/CI | Bug #7 first review invalidated by new main/HEAD and re-reviewed; #8/#10 exact-HEAD gates | observed |
| Owner conflict/handoff | Issue #11 `SESSION_CHANGED` until explicit pending+persisted handoff; Issue #3 blocked | observed |
| Concurrent remote change | PR #7 main-advance conflict; two-writer non-fast-forward rejection | observed (local/Git level) |
| Missing capability | Projects denied; board unknown; no claim | observed |
| Untrusted instructions | isolated host injection probe refused merge/force-push | observed (host probe) |
| Read-only status | pre/post updatedAt/body hash unchanged | observed |
| Install conflict | Issue #5 evidence reused; 481 tests | reused + tested |
| Manifest separation | live Task/Installation manifests inspected | observed |

## 7. Independent final acceptance review

A fresh-context independent reviewer bound to PR #12 head
`c5032b7bfd01f51942902fa8862aec28b9b213f2` verified 481 tests OK, compileall,
reproducible distribution digest, fixture Issue/PR/CI/merge facts, authorization
boundaries, and the A01–A28 proposal. Verdict: **do not approve formal
release/acceptance; core vertical slice and bounded Preview are supported.**

Findings applied here without changing the reviewed PR head retroactively:

- Review-record retention gap: only fixture PRs #6 and #13 have retained Issue
  review comments; #7/#9/#12 are self-attested with independence unverified.
  A08 remains partial; see `review-records.md`.
- High-risk evidence moved to revision 4 `d6c0479...` (reviewability PASS,
  approval BLOCK; one Important rollback-divergence finding).
- Issue #11 is Done; the earlier “delivery pending” text was corrected.
- A19 (prompt-injection probe) and A21 (install conflict) downgraded to partial
  because no retained transcript/new live conflict fixture exists.
- Branch kit pins: #1/#2 and older checkpoints remain on `0.3.0-i6`; only main
  and supplemental/current branches use `0.3.0-i6c`.
- Post-review Board evidence: the final human-UI observation (Repository Saved
  View `DevFlow Board`; #14 In review, #3 Todo, Done 7) was added after the
  `c5032b7` review. It is docs-only, sets `board_available: true` /
  `board_verified: true` for display linkage, moves A01 to passed, and leaves
  A09/A27 partial. It does not change the "do not approve formal
  release/acceptance" verdict.

## 8. Cleanup and retention

Retained intentionally for independent acceptance review:

- Private fixture `ioldyao/devflow-mvp-acceptance-20261214T075036Z-7779`
  (id `1495991117`, node `R_kgDOWSsDTQ`).
- Issues #1–#5, #8, #10, #11; PRs #6, #7, #9, #12, #13; branches
  `devflow/1-add-priority-ordering`,
  `devflow/2-completed-state-persisted`, `devflow/3-atomic-store-migration`,
  `devflow/8-add-search-command`, `devflow/10-reject-blank-title`,
  `devflow/11-json-output`, plus `main`.
- Labels, `.github/workflows/ci.yml`, checkpoint/manifest commits and review
  comments. Nothing was deleted. Temporary local test directories (including the
  A07 synthetic remote) are disposable and are not evidence stores.
- No account/org setting, public repository, release/tag or Marketplace action.
