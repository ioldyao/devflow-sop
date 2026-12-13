# Issue #4 — targeted checkpoint, handoff, and recovery research

Status: **TARGETED REUSE REVIEW.** This record reuses the source review already
performed for the v0.2 design and Issue #3. It does not start a new ecosystem
survey and does not copy implementation or report text.

## 1. Source revisions and licenses

The exact revisions and licenses are those recorded in
[`issue-3-upstream-workflow-review.md`](issue-3-upstream-workflow-review.md) and
[`reference-workflows-source-review.md`](reference-workflows-source-review.md):

| Source | Revision | License | Issue #4 relevance |
|---|---|---|---|
| [CCPM](https://github.com/automazeio/ccpm) | `0bcfabb516913b6d484f20a8c9e449fae8e0c0ee` | MIT | Persistent task material, progress, handoff, branch/worktree assumptions |
| [GSD](https://github.com/gsd-build/get-shit-done) | `bdcaab2c752d9a33a1a1ca9acf3a3c81fb991815` | MIT | Fresh context, disk/Git state, phase continuation, resume-project |
| [Superpowers](https://github.com/obra/superpowers) | `522986dabe61efd8bee711a6ffe30df679cf6195` | MIT | Workspace isolation, independent execution/review, verification |
| [OpenSpec](https://github.com/Fission-AI/OpenSpec) | `288182470c89874d098609396b98ce129ff4d4ab` | MIT | Current specs vs changes, archive/history, `not verified` |
| [PRP](https://github.com/Wirasm/prp) | `435292597e7b04f64f8f275da9d2c985c4251281` | MIT | Task contract, implementation report, progress/handoff evidence |
| [Agentic Engineering Field Study](https://github.com/ianhxu/agentic-engineering-field-study) | `2d062706483c5bca3faf79febb0f59cd1f639c25` | CC BY 4.0 | Context, harness, and loop engineering concepts (paraphrased) |
| [gstack](https://github.com/garrytan/gstack) | `2359c0272d64f5286d106a4e3549d64f79a9cb73` | MIT | Lean checkpoint schema, drift states, exact-tree handoff |

The Field Study is research text, not software. Only concepts are paraphrased
with attribution; no report text is copied. No third-party code is vendored.

## 2. Adopt / adapt / reject

### CCPM

**Adopt the information shape, not the storage model.**

- Adopt: completed / in-progress / remaining / blockers / next-step /
  acceptance-status shaped handoff material.
- Adopt: task-to-issue traceability and explicit branch/worktree awareness.
- Adapt: persist the shape in the Git Task Manifest and Issue snapshot, not in
  local frontmatter or `.claude/epics`.
- Reject: local frontmatter as live state authority, mandatory `.claude/prds`
  and `.claude/epics`, local-first sync, parallel writers in one task/worktree,
  fixed `main`/worktree assumptions, automatic merge/push/branch deletion, a
  central PM Agent, and full PRD/epic ceremony for Lightweight tasks.

### GSD

- Adopt: fresh-context bounded reads, disk/Git state instead of long chat,
  explicit phase continuation, plan/verification gates, and resume-oriented
  summaries.
- Reject: `.planning/` as a second state store, background manager, autonomous
  phase runner, agent teams, and parallel code writers.
- Adapt: "fresh session + durable artifacts" becomes read-only resume discovery
  over GitHub native facts, the task branch, the Task Manifest, and docs at
  recorded SHAs.

### Superpowers

- Adopt: isolated worktrees, independent review, verification-before-completion,
  and explicit stop conditions.
- Reject: fixed "never on main" assumptions, automatic branch creation,
  worktree hooks that edit project files, and mandatory global bootstrap.
- Adapt: worktree creation is a separate authorized action after resume; resume
  itself never checks out or modifies code.

### OpenSpec

- Adopt: current-vs-change thinking, archive/history preservation, explicit
  `not verified`, and artifact dependencies without hard phase locks.
- Reject: the full CLI/schema/store framework, mandatory `openspec/` layout, and
  heavyweight ceremonial flow.
- Adapt: manifest schema and evidence references must interoperate with existing
  `docs/specs`, `docs/plans`, `docs/superpowers`, `openspec`, or project-chosen
  paths; no forced migration.

### PRP

- Adopt: durable task contract, plan/report handoff, exact evidence binding,
  fresh-context review, and progress evidence.
- Reject: home-directory authoritative store, generated triplication, plugin
  dependency, and local-only plans/reports.
- Adapt: handoff and recovery context are committed in the task branch and
  pointed to from the Issue snapshot.

### Agentic Engineering Field Study

- Adopt: context isolation, progressive disclosure, filesystem/Git as durable
  memory, one writer per code task, verification as the binding constraint, and
  hard limits outside the loop.
- Reject: long-history startup, auto-generated context as a substitute for
  curated rules, a permanent controller, an always-on loop, and parallel code
  writers.
- Adapt: resume reads only the Issue snapshot, native facts, branch/Manifest,
  current docs, and relevant code; it does not require old chat or all history.

### gstack (secondary)

- Adopt: lean checkpoint fields, provenance/drift states, and exact-tree
  verification handoff.
- Reject: local `~/.gstack` state root, host-mutating hooks, heavy runtime, and
  repository-specific conventions as core requirements.
- Adapt: checkpoint provenance is committed in Git; remote HEAD is always
  resolved live.

## 3. Conclusion for Issue #4

The reusable value is in **contracts and verification semantics**, not in
another runtime or state store. Issue #4 therefore keeps:

- GitHub native facts as live authority;
- Git Task Manifest as a checkpoint-bound historical recovery record;
- Git push as the real conditional write, with no force-push;
- one execution owner and one writer per code task;
- read-only resume discovery that never auto-claims, auto-checkouts, or
  auto-modifies;
- explicit authorization for checkpoint commit, push, handoff, tracker update,
  and any new workspace;
- no database, lock service, scheduler, controller, or local write queue.

The design does not implement any upstream source and does not start a new
large research round.

## 4. C1–C10 design follow-up

The later C1–C10 review did not add a new upstream study. It strengthened these
contracts:

- fast-forward push is conditional protection, not atomic CAS;
- index/selected-path and outgoing-range verification;
- explicit push target/source/destination;
- handoff `accept_pending_persistence` and manifest-only persistence;
- local object vs remote-ref containment vs confirmed remote recoverability;
- historical manifests as historical-only context;
- local-only `verified_at` semantics;
- local/remote/manifest-only checkpoint modes and existing-commit checkpoints;
- committed manifest locator for custom paths;
- read-only resume with an explicit fetch/namespace boundary.

The dispositions and seven implementation decisions are recorded in
[`../specs/issue-4-c1-c10-closure.md`](../specs/issue-4-c1-c10-closure.md).
