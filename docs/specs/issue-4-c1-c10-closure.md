# Issue #4 — C1–C10 design closure

Status: **DESIGN CLOSURE; Slice A and Slice B implemented locally; final
independent review pending.** This record applies the C1–C10 review findings to
the existing Issue #4 design set. It does not introduce a new state authority,
lock, database, scheduler, controller, provider framework, or broader
permission model. R1–R10 review fixes and the local Slice B implementation are
recorded in the evidence file; real GitHub E2E remains Issue #6.

- Independent review binding: `15ae929bcd00c4a315dba5f94c39e484daca544e`
- Branch: `design/issue-4-durable-checkpoint-handoff-recovery`
- Draft PR: [#10](https://github.com/ioldyao/devflow-sop/pull/10)
- Base: `main` at `255a02fc72f76b16a74eb4d6a3156ab7b92d676c`
- This closure is recorded in a separate commit before Slice A implementation.

## 1. C1–C10 disposition

| ID | Finding | Disposition |
|---|---|---|
| C1 | A normal fast-forward push is not a strict expected-remote-HEAD CAS | Define `expected_remote_head`, `pre_push_observed_head`, and `actual_post_push_head` as distinct facts. Re-read the remote ref immediately before push; mismatch stops. Ordinary push uses fast-forward protection only. Report the residual race between the pre-push read and the push. Never claim atomic CAS; no lock service, force, or force-with-lease. |
| C2 | `git add -- selected-paths` can still commit pre-staged unrelated changes | Preflight inspects the existing index; unrelated or source-unknown staged paths block. Commit-before verification requires the actual index to match the explicit selected set; commit-after verification checks the actual commit range. Never reset/unstage/stash/clean the user's work. V1 supports explicit file paths (including deletions), not directories or pathspec magic; if directory support is added later, it must fully expand and verify. |
| C3 | Bare `git push`/upstream defaults can push the wrong target or extra commits | Push target is explicit: verify fetch and push URLs, normalize repository identity, reject ambiguous/multiple push URLs, and use an explicit source revision and `refs/heads/<branch>` destination. Compute and authorize the entire outgoing commit range, not just the new checkpoint. Never push tags, other branches, or unapproved local commits. Stop when target identity or range is unclear. |
| C4 | Handoff accept could deadlock the new owner before manifest persistence | Define `offered`, `accept_pending_persistence`, `persisted`, `rejected`, `cancelled`, `superseded`, and conflict reporting. The expected intermediate state (Issue assignee updated, manifest owner still old) is persisted as a handoff record and explicitly permits the target to perform the manifest-only owner persistence under the accepting authorization. Unexpected conflicts never auto-bypass. No lock/lease. Shared GitHub actor with different agent/session is explicit in the handoff target. |
| C5 | `git cat-file -e` proves only local object/path existence | Distinguish `object_local`, `path_resolves_at_sha`, `remote_ref_contains`, and `remote_recoverable_confirmed`. Key documents must be reachable from a confirmed retained remote checkpoint history, or from an explicitly named retained ref with its own verification. An independent clone proves recovery does not depend on source-workspace objects. |
| C6 | Historical manifest fallback could be mistaken for current state | A historical manifest provides historical context only. Report historical manifest SHA, actual remote HEAD, differences, and potentially stale owner/recovery/evidence. Unknown schema never downgrades; identity mismatch/suspicious content cannot be bypassed by an older manifest. Resume never auto-selects continuation. |
| C7 | The manifest is created before push, so `verified_at` cannot assert remote verification | Define `checkpoint.verified_at` as **local checkpoint revision verification time only**, not remote verification. Manifest validation time and remote-ref verification time/evidence are separate report/Issue/PR facts. No manifest self-reference. |
| C8 | Local checkpoint and existing commits need an explicit mode | Keep commit/push/tracker authorizations separate. Support read-only plan, local checkpoint, remote checkpoint, and manifest-only checkpoint. Local-only never claims remote recovery. An existing authorized commit may be used as the checkpoint revision; no forced empty commit. Verify all outgoing commits. |
| C9 | Custom manifest paths need recoverable discovery | Default path is `<docs.root>/<issue-number>/manifest.json`. A custom path requires a versioned, committed locator at `<docs.root>/<issue-number>/manifest.path`; discovery uses locator → default → bounded history → report unknown. It never relies only on old chat, temporary flags, or a possibly failed Issue pointer, and never scans the whole repository indefinitely. |
| C10 | “Read-only resume” needs a precise fetch/object boundary | Resume never modifies the user worktree, creates business commits, writes remotely, or claims a task. It may `ls-remote` without local writes. Fetch/object acquisition into a dedicated temporary namespace is allowed only with explicit fetch authorization, is reported, and never performs pull/checkout/merge/rebase. |

## 2. Seven accepted design decisions

1. Add an independent `devflow manifest validate` subcommand.
2. Support a manifest-only checkpoint mode.
3. If a branch was renamed and no valid pointer exists, perform bounded
   discovery and report; do not guess.
4. Manifest limit: 64 KiB; `extensions` limit: 8 KiB.
5. Historical manifest fallback: at most 50 relevant manifest-touching commits
   by default. This is a testable default, not a performance claim.
6. The Issue stores current handoff facts; the Manifest stores checkpoint-bound
   historical handoff. Their consistency and partial-failure states are
   explicit.
7. Push-unknown testing uses a real local bare remote with controlled result
   loss, not real network disruption.

## 3. Scope split

**Slice A (authorized now):**

- `devflow/manifest.py` and Task Manifest v1 validation.
- Git object/ref/commit/path query helpers.
- Identity/issue reuse.
- Checkpoint preflight/plan only.
- Read-only resume discovery.
- Branch candidates, tip/historical manifest selection, document
  reachability/remote-recoverability evidence.
- Evidence stale, Issue drift, local-only, owner/handoff conflict reporting.
- Minimal CLI wiring.
- Unit/mock/real temporary Git fixture tests.

**Slice B (implemented locally; final review pending):**

- Local/remote/manifest-only/push checkpoint execution under explicit
  authorization.
- Controlled fetch/object acquisition and partial/unknown reporting.
- Handoff `accept_pending_persistence` → `persisted` manifest-only flow.
- `devflow-checkpoint-resume` Skill and shared reference.
- Local failure-injection, fresh-clone, and Skill scenario tests.

Real GitHub checkpoint/E2E writes and merge/close/release remain separately
gated.

## 4. Architecture confirmation

This closure preserves:

- GitHub native facts as live authority;
- Task Manifest as checkpoint-bound historical recovery;
- separate checkpoint and manifest commits;
- one writer per code task;
- read-only resume by default;
- one new Skill (implemented in Slice B, not now);
- Python 3 stdlib deterministic tools;
- no database, lock service, central controller, second state store, or
  permission-model expansion.

No new overall architecture change is introduced.

## 5. Q1–Q9 limited final-review closure

The Q1–Q9 review findings are closed without a schema or architecture change:

1. Push validates the manifest/locator at the fixed source commit, not the
   worktree.
2. Checkpoint durability, artifact reachability, and remote recovery are
   separate claims.
3. First owner declaration requires authenticated actor, compatible assignee,
   and explicit authorization; replacement requires handoff/takeover.
4. Pending handoff is manifest-only; injected records are refused; local and
   remote persistence are distinct.
5. Custom manifests use the canonical committed locator and versioned names;
   unsafe/untracked/unrelated targets stop.
6. Only the authorized task ref is pushed; tag/submodule/mirror/extra-URL/
   rewrite risks are refused or overridden.
7. Post-side-effect exceptions preserve observed commits and unknown state.
8. Recorded checkpoint, manifest commit, push source, and remote HEAD are
   separate.
9. Configured hooks/signing are respected or the operation is refused.

Final-gate supplements:

- fetch/read and push targets must resolve to the same repository; pre/post
  HEAD reads use the actual push target;
- a local-only persisted handoff blocks normal code checkpoints until its
  commit is confirmed on the remote; only an authorized push may save it;
- full remote recovery requires a complete recovery context, not only durable
  refs/artifacts;
- a push exception with the actual target already at the source SHA records
  target-confirmed durability while leaving the command result unknown;
- missing handoff branch/checkpoint/target agent/session bindings are conflicts,
  not skipped.

Local evidence is in [`slice-b-local-tests.md`](../evidence/issue-4/slice-b-local-tests.md).
