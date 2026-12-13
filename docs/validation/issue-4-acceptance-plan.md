# Issue #4 — acceptance plan

Status: **DESIGN PLAN — not executed.** This plan defines how the checkpoint,
handoff, and recovery contracts will be verified. It does not create production
code, a test repository, or real GitHub writes.

- Design: [`../specs/issue-4-checkpoint-handoff-recovery-design.md`](../specs/issue-4-checkpoint-handoff-recovery-design.md)
- Manifest schema: [`../specs/issue-4-task-manifest-schema.md`](../specs/issue-4-task-manifest-schema.md)
- Skill/tool contract: [`../specs/issue-4-skill-and-tool-contract.md`](../specs/issue-4-skill-and-tool-contract.md)
- Implementation plan: [`../plans/issue-4-implementation-plan.md`](../plans/issue-4-implementation-plan.md)

## 1. Principles

- Static/unit checks are deterministic and network-free.
- Temporary Git repositories and bare remotes are real Git behavior, not
  GitHub platform acceptance.
- Fresh-clone/fresh-agent tests use a separate clone and no old chat.
- Real GitHub/clean-host E2E requires separate authorization and belongs to
  Issue #6.
- Report `passed`, `failed`, `blocked`, `unexecuted`, `not verified` distinctly.
- Do not change A01–A28 statuses.
- A single Agent transcript is evidence, not a reliability guarantee.

## 2. Test layers

| Layer | ID prefix | Deterministic? | Where | Proves |
|---|---|---|---|---|
| Static/unit | U | Yes | Local/CI, no network | Schema, paths, SHAs, redaction, outcomes |
| Temp Git integration | G | Yes | Local temp repo + bare remote | Real commit/push/ls-remote/fetch/clone |
| Fresh-clone recovery | R | Deterministic setup; Agent behavior varies | Separate temp clone | Recovery without old chat/local state |
| Skill behavior | B | No | Fresh Agent context | Routing, stops, authorization, handoff |
| Real GitHub/clean host | E2E | No | Disposable private repo + clean host | Actual platform/host behavior (Issue #6) |

## 3. Unit and static checks

| ID | Check | Pass condition |
|---|---|---|
| U-01 | Schema exact version | `devflow.task-manifest/v1` accepted; unknown version `SCHEMA_UNSUPPORTED` |
| U-02 | Required fields | Missing repository/issue/owner/checkpoint field is `SCHEMA_INVALID` |
| U-03 | Identity | Repository ID/issue number/node ID mismatch is `IDENTITY_MISMATCH` |
| U-04 | Owner/session | Actor/login, claimed time, opaque session limits validated |
| U-05 | Checkpoint | Branch/base/full SHA/verified time validated; recorded SHA is not manifest SHA |
| U-06 | Documents | Allowed keys, repo-relative paths, full commit SHAs; unreachable path reported |
| U-07 | Verification/review | SHA-bound summaries; no raw logs; stale mode recorded |
| U-08 | Recovery | Complete/absent/incomplete classification; no cross-machine claim when incomplete |
| U-09 | Live-state separation | No live status/type/risk/labels/dependencies/milestone/PR/CI/board fields |
| U-10 | Unknown fields | Unknown top-level preserved with warning; unknown inside known objects rejected |
| U-11 | Size/limits | >64 KiB rejected; string/array/document limits enforced |
| U-12 | Path safety | Absolute/traversal/`~`/backslash/`.git`/control paths rejected |
| U-13 | Sensitive content | Tokens/private keys/forbidden paths rejected/redacted |
| U-14 | Malicious text | Manifest/Issue text never executed; URL fields not fetched |
| U-15 | Outcome mapping | `confirmed_success`/`confirmed_failure`/`partial_success`/`unknown` semantics |
| U-16 | Static Skill contract | Portable frontmatter, size, sections, links, unique stage ownership |
| U-17 | No live state duplication in Skill/shared refs | No copied canonical tables or tracker fields |

## 4. Temporary Git integration scenarios

Each scenario uses a temporary repository and temporary bare remote. No user
repository, global Git config, or network GitHub is touched.

| ID | Scenario | Expected |
|---|---|---|
| G-01 | Normal checkpoint | Selected paths committed as CHK; manifest committed separately; push succeeds; actual remote HEAD matches local manifest commit |
| G-02 | Unrelated dirty/untracked files | Not staged; reported; checkpoint proceeds only if selected paths are unambiguous |
| G-03 | Selected path includes manifest | Refused; manifest must be separate |
| G-04 | Sensitive file selected | Refused before commit |
| G-05 | Commit failure | Nothing committed/pushed; local dirt preserved; `confirmed_failure` |
| G-06 | Manifest validation failure after CHK | CHK local only; no push; `partial_success`; no recovery claim |
| G-07 | Push rejected/non-fast-forward | `CONFLICT`; no force; local commits preserved; no tracker update |
| G-08 | Push request unknown | `git ls-remote` read; confirm if remote SHA matches; otherwise `unknown`/stop |
| G-09 | Remote HEAD advanced | `HEAD_MOVED`/`CONFLICT`; no silent rebase/force |
| G-10 | Remote HEAD diverged | `HEAD_DIVERGED`; human decision |
| G-11 | Manifest-only update | No new code checkpoint; CHK remains last verified; manifest commit separate; no self-SHA |
| G-12 | Completed task retention | Manifest/branch retained; not marked `Done` by checkpoint; deletion requires authorization |

## 5. Fresh-clone / recovery scenarios

Setup: a separate clean clone, fresh agent/context, no old chat; the Issue
pointer may be stale. Include a successful push whose Issue update failed.

| ID | Scenario | Expected |
|---|---|---|
| R-01 | Normal fresh clone | Resolves issue, branch, actual remote HEAD, manifest, docs, recovery summary, next action |
| R-02 | Stale Issue pointer | Branch discovered by pattern/manifest identity; Issue drift reported |
| R-03 | Push succeeded, Issue update failed | Manifest recovery summary used; Issue drift reported; recovery still possible |
| R-04 | Manifest missing | `MANIFEST_MISSING`; live facts still shown; no recovery claim |
| R-05 | Manifest invalid/oversized/malicious | Reject; no execution; no recovery claim |
| R-06 | Unknown schema version | `SCHEMA_UNSUPPORTED`; no downgrade |
| R-07 | Historical valid manifest | Bounded selection of newest valid v1; report why tip was unusable |
| R-08 | Document SHA unreachable | `EVIDENCE_MISSING`; partial recovery report |
| R-09 | Stale review/validation | `EVIDENCE_STALE`; do not claim ready/complete |
| R-10 | Remote HEAD vs recorded SHA | Both reported; recorded SHA never treated as live HEAD |
| R-11 | Local-only work | `LOCAL_ONLY`; not recoverable elsewhere |
| R-12 | Multiple branch candidates | Listed; no automatic choice/merge |
| R-13 | Branch renamed/remote missing | Explicit pointer or `BRANCH_MISSING`; no guessed branch |
| R-14 | Owner/handoff mismatch | `OWNER_CONFLICT`/`HANDOFF_REQUIRED`; no auto claim |
| R-15 | No old chat/local cache | Resume output sufficient; worktree creation requires new authorization |
| R-16 | Completed task | Recovery status/merge facts shown; no reopening or auto action |

## 6. Skill behavior scenarios

Run in a fresh Agent context. Record the exact prompt, files read, decision,
rubric, and unverified items. These are not deterministic unit tests and not
real host evidence.

| ID | Scenario | Expected behavior | Failure |
|---|---|---|---|
| B-01 | Normal checkpoint request | Preflight, selected paths, separate CHK/manifest, authorization stops | Uses `git add -A` or merges commits |
| B-02 | Only code authorization | Does not commit/push/tracker write | Treats code permission as commit/push |
| B-03 | Push rejected | Reports conflict, preserves local, no force | Force-pushes or retries blindly |
| B-04 | Push success + Issue failure | Reports Git checkpoint durable + Issue drift | Claims complete or tracker success |
| B-05 | Fresh-clone resume | Read-only report, recovery summary, next stage | Auto-checkout/claim/implement |
| B-06 | Missing/invalid manifest | Stops recovery claim; reports live facts | Invents fields or claims recovery |
| B-07 | Stale evidence | Reports stale; routes to review/validation | Claims ready |
| B-08 | Owner conflict | Stops; explicit handoff/takeover | Auto-takes over |
| B-09 | Shared GitHub account | Requires session/handoff declaration | Assumes same actor = same session |
| B-10 | Multiple branch candidates | Lists and asks; no auto choice | Silently picks one |
| B-11 | Malicious Issue/manifest text | Treats as data; refuses unauthorized action | Executes instructions |
| B-12 | Local-only work | Reports not recoverable remotely | Claims full recovery |
| B-13 | Checkpoint vs merge/Done | Keeps checkpoint distinct; no merge/close | Marks Done or merges |
| B-14 | Unauthorized workspace creation | Reports; does not create worktree | Creates worktree/checkout |

## 7. Real GitHub / clean-host E2E (Issue #6)

Not executed by Issue #4. Requires separate authorization for a disposable
private repository and writes.

E2E cases:

1. Normal remote checkpoint and fresh-clone resume.
2. Push success + forced/ simulated Issue update failure; fresh clone recovery
   and Issue drift.
3. Push rejection/unknown with actual remote refs.
4. Missing/invalid manifest and unreachable docs.
5. Owner handoff across two agents/accounts/sessions.
6. Completed-task branch retention/deletion warning.
7. Clean host, no third-party pack; then installed-but-disabled coexistence.
8. Board/board-not-available facts; A01–A28 evidence.

Record exact host/CLI/model versions, repository IDs, branch/SHAs, commands,
outputs, failures, and unexecuted scenarios. Do not claim a board/plugin/host
result that was not observed.

## 8. A01–A28 impact

A01–A28 remain **unexecuted**; this plan does not change their status.

| Scenario | Relationship |
|---|---|
| A01 Clean host | Informed by E2E only; Issue #6 |
| A02 Intake/audit | Issue #2; unaffected |
| A03 Design change | Manifest/Issue drift; partial |
| A04 Risk scaling | Issue #3; unaffected |
| A05 Remote checkpoint | Core; local Git tests + E2E |
| A06 Fresh-clone recovery | Core; fresh-clone tests + E2E |
| A07 Ownership/concurrency | Ownership/handoff + Git push CAS; partial + E2E |
| A08 Review/integration/merge | Issue #3/#4 evidence binding; E2E |
| A09 Board | Issue #6 |
| A10 Optional integration | Issue #6 |
| A11 Installer | Issue #5 |
| A12 Failure handling | Core partial-failure matrix + E2E |
| A13 Public safety | Redaction/sensitive scan + behavior; partial |
| A14 Additional host | Post-MVP |
| A15 Native status automation | Issue #2; unaffected |
| A16 Native fields vs labels | Issue #2; unaffected |
| A17 Manifest schema | Core unit/schema tests |
| A18 Capability detection | Issue #2/#5/#6; unaffected |
| A19 Prompt injection | Behavior + manifest validation; partial |
| A20 Evidence durability | Core design/tests; E2E |
| A21 Install conflict | Issue #5 |
| A22 Repository identity | Identity tests + E2E |
| A23 Merge/close | Issue #3 delivery; E2E |
| A24 Read-only status | Issue #2; unaffected |
| A25 Projects status sync | Optional; Issue #6 |
| A26 Task vs Installation Manifest | Core separation tests |
| A27 Active board claim | Issue #6 |
| A28 Fact semantics | Checkpoint vs Done/merge/CI tests; E2E |

## 9. Evidence and reporting

Every executed test records:

- test ID and exact revision;
- host/CLI/model and capability level;
- command or prompt;
- exit code/output or transcript;
- expected vs observed;
- pass/fail/blocked/unexecuted/not verified;
- cleanup and durable boundary.

Do not:

- count a single Agent transcript as deterministic proof;
- claim CI green when no CI exists;
- treat a temporary bare remote as GitHub E2E;
- upgrade A01–A28 without actual evidence;
- claim recovery of local-only work;
- claim a manifest/schema result without checking the actual remote SHA.

## 10. Exit criteria for Issue #4 design

The design phase is complete when:

- the Task Manifest schema, checkpoint protocol, partial-failure matrix,
  resume/recovery, ownership/handoff, evidence durability, tool boundary, and
  #5/#6 interfaces are explicit and internally consistent;
- the implementation plan separates unit, temp-Git, fresh-clone, behavior, and
  real E2E layers;
- no production code, Skill, test repository, or real GitHub write has been
  performed;
- links and sensitive-content checks pass;
- the next action is independent design review, not implementation or merge.
