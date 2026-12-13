# Issue #4 — acceptance plan

Status: **LOCAL EXECUTION IN PROGRESS.** Slice A and Slice B unit, temporary-Git,
failure-injection, and fresh-clone checks are implemented locally. Real
GitHub/clean-host E2E and A01–A28 acceptance remain Issue #6. This plan does not
create a real GitHub test repository or claim platform acceptance.

- Design: [`../specs/issue-4-checkpoint-handoff-recovery-design.md`](../specs/issue-4-checkpoint-handoff-recovery-design.md)
- C1–C10 closure: [`../specs/issue-4-c1-c10-closure.md`](../specs/issue-4-c1-c10-closure.md)
- Manifest schema: [`../specs/issue-4-task-manifest-schema.md`](../specs/issue-4-task-manifest-schema.md)
- Skill/tool contract: [`../specs/issue-4-skill-and-tool-contract.md`](../specs/issue-4-skill-and-tool-contract.md)
- Implementation plan: [`../plans/issue-4-implementation-plan.md`](../plans/issue-4-implementation-plan.md)

## 1. Principles

- C1–C10 closure and the seven decisions are binding for Slice A.
- Static/unit checks are deterministic and network-free.
- Temporary Git repositories and bare remotes are real Git behavior, not
  GitHub platform acceptance.
- Fresh-clone/fresh-agent tests use a separate clone and no old chat.
- Real GitHub/clean-host E2E requires separate authorization and belongs to
  Issue #6.
- Report `passed`, `failed`, `blocked`, `unexecuted`, `not verified` distinctly.
- Do not change A01–A28 statuses.
- A single Agent transcript is evidence, not a reliability guarantee.

Slice A does **not** execute production commit/push/handoff writes. It exercises
read-only Git queries and plan/preflight. Temporary test fixtures may create
commits, push to a local bare remote, fetch, and clone.

## 2. Test layers

| Layer | ID prefix | Deterministic? | Where | Proves |
|---|---|---|---|---|
| Static/unit | U | Yes | Local/CI, no network | Schema, paths, SHAs, redaction, outcomes |
| Temp Git integration | G | Yes | Local temp repo + bare remote | Real commit/push/ls-remote/fetch/clone |
| Fresh-clone recovery | R | Deterministic setup; Agent behavior varies | Separate temp clone | Recovery without old chat/local state |
| Skill behavior | B | No | Fresh Agent context | Routing, stops, authorization, handoff |
| Real GitHub/clean host | E2E | No | Disposable private repo + clean host | Actual platform/host behavior (Issue #6) |

## 2.1 C1–C10 acceptance mapping

| ID | Slice A test focus | Slice B/E2E focus |
|---|---|---|
| C1 | Plan reports expected/pre-push HEAD; no write; residual race documented | Push re-read, post-push actual HEAD, no CAS claim |
| C2 | Existing index/staged paths inspected; unrelated staged blocks; selected files explicit | Commit-before/after index/range verification |
| C3 | Fetch/push URLs, target identity, outgoing range/digest, tags/branches excluded | Explicit remote/source/destination push |
| C4 | Handoff states/conflict reporting read-only | Assignee update, pending persistence, manifest-only persisted owner |
| C5 | object_local/path_resolves/remote_ref_contains/remote_recoverable; independent clone | Real remote ref retention/recovery |
| C6 | Historical manifest selection and historical-only report | Fresh-clone historical recovery |
| C7 | `verified_at` treated as local-only; remote verification absent | Remote verification report/Issue fact |
| C8 | Plan distinguishes local/remote/manifest-only; existing authorized HEAD | Local/remote apply modes |
| C9 | Locator/default/bounded history; custom path | Manifest-only persistence/locator commit |
| C10 | Resume no worktree writes; optional fetch boundary | Host/fetch behavior E2E |

## 3. Unit and static checks

| ID | Check | Pass condition |
|---|---|---|
| U-01 | Schema exact version | `devflow.task-manifest/v1` accepted; unknown version `SCHEMA_UNSUPPORTED` |
| U-02 | Duplicate JSON keys | Duplicate keys rejected before semantic validation |
| U-03 | Required fields | Missing repository/issue/owner/checkpoint field is `SCHEMA_INVALID` |
| U-04 | Identity | Repository ID/issue number/node ID mismatch is `IDENTITY_MISMATCH` |
| U-05 | Owner/session | Actor/login, claimed time, opaque session limits validated |
| U-06 | Checkpoint | Branch/base/full SHA/local `verified_at` validated; recorded SHA is not manifest SHA |
| U-07 | Documents | Allowed keys, repo-relative paths, full commit SHAs; local/path/remote reachability distinct |
| U-08 | Verification/review | SHA-bound summaries; no raw logs; stale mode recorded |
| U-09 | Recovery/handoff | Complete/absent/incomplete; allowed handoff states; pending persistence is recoverable |
| U-10 | Live-state separation | No live status/type/risk/labels/dependencies/milestone/PR/CI/board fields |
| U-11 | Unknown fields | Unknown top-level preserved with warning; unknown inside known objects rejected |
| U-12 | Size/limits | >64 KiB manifest or >8 KiB extensions rejected |
| U-13 | Path/symlink safety | Absolute/traversal/`~`/backslash/`.git`/control paths and symlink escapes rejected |
| U-14 | Sensitive content | Tokens/private keys/forbidden paths rejected without printing values |
| U-15 | Malicious text | Manifest/Issue text never executed; URL fields not fetched |
| U-16 | Outcome mapping | `confirmed_success`/`confirmed_failure`/`partial_success`/`unknown` semantics |
| U-17 | Static Skill contract | Portable frontmatter, size, sections, links, unique stage ownership (Slice B) |
| U-18 | No live state duplication | No copied canonical tables or live tracker fields in Skill/shared refs |
| U-19 | Locator/path discovery | Locator/default/bounded history (max 50); no whole-repo scan |
| U-20 | Historical manifest | Report manifest SHA/remote HEAD/stale fields; no schema downgrade or auto-resume |

## 4. Slice A checkpoint-plan scenarios

Slice A does **not** execute production commits, pushes, or tracker writes. These
scenarios test the read-only plan/preflight against real temporary Git facts.

| ID | Scenario | Expected |
|---|---|---|
| P-01 | Clean branch, no selected changes | Read-only plan; no commit/push |
| P-02 | Explicit selected file paths | Proposed path set is exact; no broad staging |
| P-03 | Unrelated dirty/untracked paths | Reported; not selected or modified |
| P-04 | Pre-existing unrelated/unknown staged path | Plan blocked with `INDEX_CONFLICT`; no reset/unstage |
| P-05 | Directory/pathspec magic/symlink escape | Refused; v1 allows explicit files only |
| P-06 | Sensitive path/content | Refused without printing sensitive value |
| P-07 | Wrong branch/base/owner | Plan blocked; no write |
| P-08 | Expected remote HEAD differs from pre-push observed HEAD | `REMOTE_HEAD_CHANGED`; no push plan authorization |
| P-09 | Remote/push URL identity mismatch or multiple push URLs | Refused; no implicit target |
| P-10 | Outgoing commits include tags/other branches/unapproved history | Report full range/digest; blocked unless authorized range matches |
| P-11 | Existing authorized commit as CHK | Accepted without empty commit; outgoing range still inspected |
| P-12 | Local-only mode | Clearly local-only; no remote recovery claim |

## 5. Temporary Git integration scenarios (planned for Slice A)

Each scenario uses a temporary repository and temporary bare remote. No user
repository, global Git config, or network GitHub is touched. These are real Git
tests; their result is not GitHub E2E.

| ID | Scenario | Expected |
|---|---|---|
| G-01 | Local object exists but not reachable from remote ref | `local`/`remote_unverified`, not `remote_recoverable_confirmed` |
| G-02 | Object reachable from retained remote branch | Confirmed remote-ref containment |
| G-03 | Independent clone | Same manifest/docs/remote HEAD result without source workspace objects |
| G-04 | Manifest locator custom path | Locator resolves; manifest validates |
| G-05 | Locator missing and default missing | `MANIFEST_PATH_UNKNOWN`; bounded scan only |
| G-06 | Historical manifest in last 50 commits | Selected and reported as historical-only |
| G-07 | Manifest older than 50 relevant commits | Not selected; `MANIFEST_MISSING`/bounded-limit report |
| G-08 | Multiple branches for same issue | All candidates listed; no auto choice |
| G-09 | Renamed branch with explicit pointer | Resolved by pointer |
| G-10 | Renamed branch with no pointer | `BRANCH_MISSING` after bounded discovery |
| G-11 | Local-only commit/untracked work | `LOCAL_ONLY`; not remote recoverable |
| G-12 | Shared actor, different session | `SESSION_CHANGED`/`HANDOFF_REQUIRED`; no auto claim |

## 6. Fresh-clone / recovery scenarios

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
| R-17 | Local object exists, remote ref does not contain it | `EVIDENCE_UNRECOVERABLE`; no remote recovery claim |
| R-18 | Resume with `--allow-fetch` | Dedicated temp ref/objects reported; no pull/checkout/merge/rebase; worktree unchanged |
| R-19 | Historical manifest only | `MANIFEST_HISTORICAL`; historical context, actual remote HEAD, stale fields reported; no auto-continue |

### 6.1 Handoff scenarios

| ID | Scenario | Expected |
|---|---|---|
| H-01 | Offer | Issue records target actor/session; assignee unchanged |
| H-02 | Accept | Explicit accept; Issue assignee changes only through `devflow-task`; Manifest may be pending |
| H-03 | Accept pending persistence | Target can perform authorized manifest-only checkpoint to persist owner; no deadlock |
| H-04 | Manifest-only persistence failure | Issue/Manifest mismatch reported as pending and retryable under same accepted authorization |
| H-05 | Reject/cancel | Historical offer state recorded; owner unchanged |
| H-06 | Unexpected owner/assignee/current actor mismatch | `HANDOFF_CONFLICT`/`OWNER_CONFLICT`; stop, no auto bypass |
| H-07 | Shared actor, different agent/session | Explicit session target required; no actor-only continuity assumption |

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

## 11. Q1–Q9 regression acceptance

Temporary Git/bare-remote tests must demonstrate:

- push refuses an untracked or uncommitted worktree manifest even when the
  worktree manifest is locally valid;
- a document committed only on another local branch is not remotely
  recoverable, and push does not claim full recovery;
- first-owner actor/assignee/authorization conflicts stop; existing owners
  require handoff/takeover;
- pending handoff allows only manifest-only persistence, with local and remote
  persistence separately reported;
- custom manifest/locator names and paths are canonical, committed together,
  and safe against untracked, unrelated, symlinked, or conflicting targets;
- follow-tags, submodule, mirror, extra push URL, URL rewrite, and pre-push
  policy scenarios send only the authorized task ref or stop;
- staging, commit-scope, manifest, push-timeout, and post-read failures preserve
  observed SHAs and unknown state;
- checkpoint, manifest, push-source, and remote-HEAD SHAs are distinct;
- commit hooks and signing are not bypassed.

Real GitHub E2E, clean-host installation, and A01–A28 acceptance remain Issue
#6 and are not claimed by these local tests.
