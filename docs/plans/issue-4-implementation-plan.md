# Issue #4 — implementation plan

Status: **Slice A and Slice B implemented locally; independent final review
pending.** Slice A implements manifest validation, Git read/query mechanics,
checkpoint preflight/plan, and read-only resume discovery. Slice B implements
authorized local/remote/manifest-only apply, controlled fetch, handoff
persistence, partial/unknown outcomes, and the `devflow-checkpoint-resume`
Skill. Real GitHub checkpoint E2E and clean-host/A01–A28 acceptance remain
Issue #6 under separate authorization.

- Design: [`../specs/issue-4-checkpoint-handoff-recovery-design.md`](../specs/issue-4-checkpoint-handoff-recovery-design.md)
- Manifest schema: [`../specs/issue-4-task-manifest-schema.md`](../specs/issue-4-task-manifest-schema.md)
- Skill/tool contract: [`../specs/issue-4-skill-and-tool-contract.md`](../specs/issue-4-skill-and-tool-contract.md)
- C1–C10 closure: [`../specs/issue-4-c1-c10-closure.md`](../specs/issue-4-c1-c10-closure.md)
- Acceptance: [`../validation/issue-4-acceptance-plan.md`](../validation/issue-4-acceptance-plan.md)
- Research: [`../research/issue-4-checkpoint-recovery-review.md`](../research/issue-4-checkpoint-recovery-review.md)
- Base: `main` at `255a02fc72f76b16a74eb4d6a3156ab7b92d676c`
- Issue: [#4](https://github.com/ioldyao/devflow-sop/issues/4)

## 1. Goal

Implement the read-only half of the checkpoint/recovery module with enough
deterministic mechanics to make later write execution reviewable and safe:

- validate the Task Manifest v1;
- inspect Git objects/refs/commits/paths without modifying the worktree;
- produce a checkpoint preflight/plan with index, target, remote HEAD, outgoing
  range, manifest, document, and authorization evidence;
- discover a recoverable task read-only from a fresh clone/agent;
- report branch candidates, historical manifests, evidence staleness,
  Issue drift, local-only work, and owner/handoff conflicts.

## 2. Slice A / Slice B split

### Slice A (authorized now)

- `devflow/manifest.py`: Task Manifest v1 validation.
- `devflow/gitfacts.py`: fixed Git object/ref/commit/path queries.
- `devflow/checkpoint.py`: checkpoint preflight/plan only.
- `devflow/resume.py`: read-only discovery.
- Minimal CLI: `manifest validate`, `checkpoint --plan`, `resume`.
- Unit/mock tests and real temporary Git/bare-remote/clone fixtures.

### Slice B (implemented locally; final review pending)

- `devflow/apply.py`: local/remote/manifest-only/push modes.
- `devflow/gitwrite.py`: fixed stage/commit/fetch/push operations.
- Controlled Git object acquisition into `refs/devflow/fetch/`.
- Handoff persistence and partial/unknown outcome reporting.
- `skills/devflow-checkpoint-resume/` and shared checkpoint reference.
- Failure-injection, fresh-clone, and Skill scenario tests.
- Real GitHub checkpoint/E2E writes remain Issue #6.
- Merge/close/release remain unauthorized.

Semantic implementation risk: **High-risk** (persisted recovery, Git refs,
ownership/concurrency, evidence durability, sensitive content). The native risk
field is not changed by this design round.

## 3. Files

### Slice A

```text
devflow/manifest.py        # schema/path/SHA/redaction/recovery validation
devflow/gitfacts.py        # fixed local/remote Git queries; no writes except fetch
devflow/checkpoint.py      # checkpoint preflight/plan only
devflow/resume.py          # read-only discovery/drift classification
devflow/cli.py             # manifest validate; checkpoint --plan; resume
tests/test_manifest.py
tests/test_manifest_cli.py
tests/test_ownership.py
tests/test_gitfacts.py
tests/test_checkpoint_plan.py
tests/test_checkpoint_base.py
tests/test_resume.py
tests/test_snapshot.py
tests/test_cli_checkpoint_resume.py
```

### Slice B (planned)

```text
devflow/apply.py           # local/remote/manifest-only/push execution
devflow/gitwrite.py        # fixed stage/commit/fetch/push mechanics
skills/devflow-checkpoint-resume/
  SKILL.md
  references/checkpoint-protocol.md
  references/resume.md
  references/handoff.md
  references/partial-failure.md
  references/manifest-schema.md
skills/_shared/references/checkpoint-recovery.md
tests/skill_scenarios/checkpoint-*.md
tests/test_checkpoint_apply.py
tests/test_checkpoint_base.py
tests/test_cli_checkpoint_resume.py
```

## 4. Slice A task sequence

### Task 0 — Design closure

**Files:** Issue #4 six design/research/plan/acceptance documents plus
`issue-4-c1-c10-closure.md`.

**Acceptance:** C1–C10 and the seven decisions are consistent; no new state
authority/lock/database/controller/permission model; closure committed
separately before implementation.

### Task 1 — Manifest validator

**Files:** `devflow/manifest.py`, `tests/test_manifest.py`,
`tests/test_manifest_cli.py`.

Implement:

- exact `devflow.task-manifest/v1` schema;
- required identity/owner/checkpoint fields;
- optional documents/verification/review/recovery/handoff/extensions;
- duplicate-key rejection;
- unknown schema/fields/object types;
- 64 KiB manifest / 8 KiB extensions limits;
- path safety (absolute/traversal/symlink-like/control/`.git`);
- full Git object IDs;
- sensitive content/path scan;
- live-state duplication rejection;
- recovery complete/absent/incomplete;
- issue/repository identity comparison;
- `SCHEMA_UNSUPPORTED`, `SCHEMA_INVALID`, `MANIFEST_TOO_LARGE`,
  `SENSITIVE_CONTENT`, `PATH_INVALID`, `SHA_INVALID`,
  `LIVE_STATE_DUPLICATION`, `IDENTITY_MISMATCH`,
  `RECOVERY_CONTEXT_INSUFFICIENT`.

Tests: duplicate keys, unknown schema, missing fields, wrong types, oversize,
extensions, sensitive values, path traversal, SHA forms, valid recovery,
missing recovery, live-state keys, top-level unknown field.

### Task 2 — Git facts/query layer

**Files:** `devflow/gitfacts.py`, `tests/test_gitfacts.py`.

Implement read-only, shell-free, fixed Git operations:

- `status --porcelain=v1 -z`;
- `diff --cached --name-status -z`;
- `rev-parse --verify`;
- `symbolic-ref --short HEAD`;
- `remote get-url --all` and `--push`;
- `ls-remote --heads`;
- `cat-file -t`, `cat-file -e <sha>:<path>`, `show <sha>:<path>`;
- `merge-base --is-ancestor`, `rev-list`;
- `worktree list` (read-only);
- optional authorized `fetch` into a dedicated temporary ref.

No general Git command builder, no shell, no arbitrary options from
manifest/Issue text. Use deterministic environment and no user/global config
in tests.

### Task 3 — Checkpoint preflight/plan

**Files:** `devflow/checkpoint.py`, `tests/test_checkpoint_plan.py`.

Implement read-only plan:

- identity/issue/config/base/branch/owner;
- existing index/staged paths; unrelated/unknown staged block;
- selected-file validation (no directories/pathspec magic/globs);
- sensitive path/content scan;
- manifest path/locator and validation;
- fetch/push URL and target identity;
- expected remote HEAD, pre-push observed HEAD (same in plan), actual local HEAD;
- outgoing commit range/digest from the remote/base;
- local-only vs remote-capable classification;
- proposed CHK (existing HEAD or new selected set), manifest commit is not
  created;
- authorization checklist (commit/push/tracker/fetch);
- structured `plan` result with durable boundary `none`.

No commit, push, fetch, or tracker write. `--apply` is not implemented in Slice
A.

### Task 4 — Resume discovery

**Files:** `devflow/resume.py`, `tests/test_resume.py`.

Implement read-only:

- identity/issue live facts;
- branch candidates from configured pattern and explicit branch;
- bounded renamed-branch discovery; no guessing;
- remote HEAD via `ls-remote`;
- manifest path locator → default → bounded history (max 50);
- tip/historical manifest selection; historical context only;
- document local/path/remote-ref containment classification;
- evidence stale, Issue drift hints, local-only work, owner/handoff conflicts;
- recommended next stage, no execution;
- optional authorized fetch for object acquisition, reported; no
  pull/checkout/merge/rebase.

### Task 5 — CLI wiring

**Files:** `devflow/cli.py`, `tests/test_cli_checkpoint_resume.py`,
`tests/test_manifest_cli.py`.

Add:

```bash
python3 -m devflow manifest validate --config <path> --issue <number> \
  --manifest <path> --json

python3 -m devflow checkpoint --config <path> --issue <number> \
  --path <file> [--path ...] [--manifest <path>] --plan --json

python3 -m devflow resume --config <path> --issue <number> \
  [--branch <name>] [--manifest <path>] [--allow-fetch] --json
```

`checkpoint --apply`/local/remote/manifest-only return `CAPABILITY_MISSING` or
are not wired until Slice B. Tracker writes remain outside these commands.

### Task 6 — Tests and evidence

**Files:** unit/mock, real temp Git/bare remote/clone tests, docs/evidence.

Cover the special test list from the C1–C10 instruction:

- duplicate keys, unknown schema, oversize, extensions, sensitive content;
- illegal paths, symlink/traversal, object types, SHA forms;
- local object exists but remote not recoverable;
- historical manifest vs current HEAD;
- multiple branch candidates;
- custom manifest path/locator;
- missing/unreadable remote ref;
- uncommitted/unpushed local work;
- unrelated staged changes;
- outgoing commits outside the authorized range;
- shared actor/different session;
- Git config/remote push URL/target identity;
- untrusted manifest/Issue text cannot grant authority/execute commands;
- fresh clone does not depend on source workspace objects.

Use real bare remotes where possible; mocks are not evidence of real Git
behavior.

### Task 7 — Docs/status

Update Issue #4 snapshot, Draft PR body, implementation evidence, and any
status note. Do not claim Slice B, A01–A28, or real GitHub E2E.

## 5. Slice B task sequence (not authorized)

1. Local checkpoint apply: index verification, selected-path commit, post-commit
   range verification.
2. Remote checkpoint: expected/pre-push/actual-post-push HEAD, explicit push
   target/source/destination, outgoing digest authorization, residual race.
3. Manifest-only checkpoint and handoff `accept_pending_persistence` →
   `persisted`.
4. `devflow-checkpoint-resume` Skill and shared reference.
5. Behavior scenarios and static contract tests.
6. Real GitHub/clean-host E2E (Issue #6).

## 6. Test strategy

| Layer | What it proves | How |
|---|---|---|
| Unit/mock | Schema, paths, SHAs, redaction, outcomes | Python stdlib tests, no network |
| Real temp Git | Commit/ref/object/path/ls-remote/fetch/clone behavior | Temp repo + bare remote, isolated config |
| Fresh clone | Recovery without source workspace | Separate clone + read-only resume |
| Behavior | Skill routing/stop/authorization in Slice B | Fresh Agent contexts |
| Real GitHub/clean host | Actual platform/host behavior | Issue #6 |

## 7. Acceptance criteria for Slice A

- Valid v1 manifest passes; malformed/unknown/oversized/sensitive manifests are
  rejected with stable codes.
- No live state is accepted in the manifest.
- Checkpoint plan detects index conflicts, explicit selected paths, target/push
  URL identity, expected remote HEAD, outgoing range/digest, and authorization
  gaps without writing.
- Resume discovers branch candidates, manifest path (locator/default/history),
  actual remote HEAD, checkpoint, docs, recovery summary, drift, local-only work,
  and owner/handoff state read-only.
- Historical manifests are clearly historical-only; unknown schema never
  downgrades.
- Document evidence distinguishes local object/path from confirmed remote
  recoverability; independent clone tests pass.
- No production checkpoint commit/push, handoff mutation, Skill, test
  repository, real GitHub write, merge, close, or release.
- A01–A28 statuses unchanged.

## 8. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Manifest becomes a second state store | Strict schema and live-state rejection |
| Wrong push target/outgoing commits | Explicit remote/source/destination/range; plan-only in Slice A |
| Pre-staged unrelated changes | Index verification before/after; no reset/stash |
| Push race mistaken for CAS | expected/pre-push/actual HEAD distinction; residual race report |
| Handoff deadlock | explicit `accept_pending_persistence` + manifest-only persistence |
| Local object mistaken for remote recovery | remote-ref containment + independent clone |
| Historical manifest mistaken for current | historical-only report; no auto-continue |
| `verified_at` mistaken for remote | local-only semantics; remote report separate |
| Custom path undiscoverable | committed locator + bounded discovery |
| Fetch mutates repo unexpectedly | explicit authorization, dedicated temp ref, report |
| Tool becomes general Git CLI | fixed commands, no arbitrary options/shell |

## 9. Rollback

Additive read-only tooling:

1. Revert `devflow/manifest.py`, `gitfacts.py`, `checkpoint.py`, `resume.py`,
   CLI wiring, and tests.
2. Revert Issue #4 implementation docs/evidence.
3. Preserve design/research history; mark superseded rather than delete.
4. Do not delete Task Manifests or task branches.

No database migration/runtime state is involved.

## 10. Review focus

- Does the schema stay minimal and historical?
- Are C1–C10 and the seven decisions consistent?
- Does plan-only avoid all writes while proving the future write boundary?
- Are index/target/outgoing-range checks strong enough for Slice B?
- Is resume truly read-only with an explicit fetch boundary?
- Are historical manifests, remote recoverability, and `verified_at` honest?
- Is ownership a declaration, not a lock?
- Is the tool minimal rather than a general Git/GitHub wrapper?
- Are Slice B and #5/#6 interfaces explicit and unimplemented?

## 11. Limited final-review closure (Q1–Q9)

The follow-up review bound to `4fee989` required a bounded closure without new
architecture:

| ID | Closure |
|---|---|
| Q1 | Push validates the manifest/locator in the fixed source commit, not the worktree. |
| Q2 | Checkpoint durability, artifact reachability, and remote recovery are separate claims; unreachable docs/evidence prevent a recovery claim. |
| Q3 | First owner needs authenticated actor, compatible assignee, and explicit authorization; existing owners change only by validated handoff/takeover. |
| Q4 | Pending handoff is manifest-only; injected records are refused; local and remote persistence are distinct. |
| Q5 | Canonical committed locator and versioned file names; untracked, unrelated, symlinked, or conflicting targets stop. |
| Q6 | One explicit task ref is pushed; tags/submodules/mirror/extra URLs/rewrites are refused or overridden; actual push URL is reported. |
| Q7 | Post-side-effect failures preserve observed commits and unknown remote state; no automatic repair. |
| Q8 | Recorded checkpoint, actual manifest commit, push source, and remote HEAD are separate fields. |
| Q9 | Configured hooks/signing are respected or the operation is refused; project gates are never disabled for a checkpoint. |

No schema or overall architecture change is introduced.
