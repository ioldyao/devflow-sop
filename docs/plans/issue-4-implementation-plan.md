# Issue #4 — implementation plan

Status: **DESIGN STAGE — implementation is not authorized.** This plan sequences
the work for review. It does not create production code, a Skill, a test
repository, or real GitHub writes.

- Design: [`../specs/issue-4-checkpoint-handoff-recovery-design.md`](../specs/issue-4-checkpoint-handoff-recovery-design.md)
- Manifest schema: [`../specs/issue-4-task-manifest-schema.md`](../specs/issue-4-task-manifest-schema.md)
- Skill/tool contract: [`../specs/issue-4-skill-and-tool-contract.md`](../specs/issue-4-skill-and-tool-contract.md)
- Acceptance: [`../validation/issue-4-acceptance-plan.md`](../validation/issue-4-acceptance-plan.md)
- Research: [`../research/issue-4-checkpoint-recovery-review.md`](../research/issue-4-checkpoint-recovery-review.md)
- Base: `main` at `255a02fc72f76b16a74eb4d6a3156ab7b92d676c`
- Issue: [#4](https://github.com/ioldyao/devflow-sop/issues/4)

## 1. Goal

Implement one native stage Skill and the minimal deterministic tools needed to:

- create a remote Git checkpoint with a separate Task Manifest commit;
- verify the actual remote HEAD;
- hand off the Issue snapshot update to `devflow-task`;
- resume read-only from a fresh clone/fresh agent;
- report partial failure, drift, evidence staleness, and owner/handoff state;
- move the explicit response to a fresh clone without a database, queue,
  scheduler, or controller.

## 2. Architecture of the slice

Semantic implementation risk: **High-risk** (persisted recovery, Git refs,
concurrency/ownership, evidence durability, sensitive content). The native
risk field is not changed by this design round.

```text
devflow-status (read-only facts)
        │
        ▼
devflow-task (issue/snapshot writes)
        │
        ▼
devflow-checkpoint-resume (new)
  ├─ checkpoint: preflight → CHK commit → manifest commit → push → remote verify
  ├─ resume: live facts → branch/manifest/docs → drift/recovery report
  ├─ handoff: explicit owner transfer/conflict
  └─ recovery: classify failure/durable boundary
        │
        ▼
devflow-design-plan / implement / review / deliver (unchanged)
```

No new controller or second tracker. The Skill is a stateless stage entry
point. The deterministic tools perform fixed checks/Git operations only.

## 3. Files

### New deterministic modules

```text
devflow/manifest.py        # schema/path/SHA/redaction/recovery validation
devflow/checkpoint.py      # preflight/apply, fixed Git commit/push/ls-remote
devflow/resume.py          # read-only discovery/drift classification
```

### CLI

```text
devflow/cli.py             # manifest validate; checkpoint; resume
```

### New Skill

```text
skills/devflow-checkpoint-resume/
  SKILL.md
  references/
    checkpoint-protocol.md
    manifest-schema.md
    resume.md
    handoff.md
    partial-failure.md
```

### Canonical shared reference

```text
skills/_shared/references/checkpoint-recovery.md
```

It holds revision terms, checkpoint durable-boundary semantics, ownership, and
recovery rules shared by status/task/checkpoint/deliver. Links, not copies.

### Tests

```text
tests/test_manifest.py
tests/test_checkpoint.py
tests/test_resume.py
tests/test_handoff.py
tests/test_checkpoint_cli.py
tests/test_skill_contracts.py          # extend existing static checks
tests/skill_scenarios/checkpoint-*.md  # behavior fixtures, not automated LLM tests
```

### Documentation

- Issue #4 design/schema/Skill/tool/plan/acceptance docs;
- README/README.zh-CN issue status when implementation lands;
- roadmap note;
- Issue #4 snapshot/evidence.

## 4. Task sequence

### Task 0 — Design closure

**Files:** Issue #4 design/schema/Skill/tool/plan/acceptance docs.

**Acceptance:** independent design review approves the schema, checkpoint
sequence, partial-failure matrix, resume/ownership contract, tool boundaries,
and #5/#6 interfaces. No production code before this gate.

### Task 1 — Manifest validator (RED to GREEN)

**Files:** `devflow/manifest.py`, `tests/test_manifest.py`.

**Action:** implement deterministic validation for:

- schema version and required fields;
- repository/issue identity (live check supplied by caller);
- owner/checkpoint/document/evidence/recovery types;
- path safety and SSH/SHA format;
- size limits, unknown fields, sensitive content;
- live-state duplication rejection;
- `recovery_state` complete/absent/incomplete;
- error codes (`SCHEMA_UNSUPPORTED`, `SCHEMA_INVALID`, `MANIFEST_TOO_LARGE`,
  `SENSITIVE_CONTENT`, `PATH_INVALID`, `SHA_INVALID`,
  `LIVE_STATE_DUPLICATION`, `IDENTITY_MISMATCH`,
  `RECOVERY_CONTEXT_INSUFFICIENT`).

**Tests:** valid unfinished manifest; unknown version; missing fields; unknown
inside-object fields; unknown top-level field; oversized; malicious paths/
tokens; no live fields; absent/incomplete recovery; docs at SHA; no self-SHA.

**Verification:** `python3 -m unittest tests.test_manifest -v`.

### Task 2 — Checkpoint preflight and plan (read-only)

**Files:** `devflow/checkpoint.py`, `tests/test_checkpoint.py`.

**Action:** resolve identity/issue/config/branch/base/owner; inspect dirty/
untracked/staged paths; validate selected paths and sensitive files; validate
existing/new manifest; return a plan with exact proposed CHK/manifest path/
authorization needed.

**Tests:** wrong branch/base; integration branch; no owner; owner conflict;
unrelated dirty files; selected path overlap; manifest path selected; invalid
manifest; sensitive file; no authorization; read-only plan leaves no changes.

### Task 3 — Checkpoint apply (local commit + manifest commit)

**Files:** `devflow/checkpoint.py`, `tests/test_checkpoint.py`.

**Action:** stage explicit paths, create CHK commit, write/validate manifest,
create separate manifest commit, return exact outcomes. No push yet.

**Tests:** selected-path staging only; no `git add -A`; CHK != manifest commit;
manifest has no own SHA; manifest-only mode; commit failure; manifest failure
after commit; local-only durable boundary.

### Task 4 — Push and remote verification

**Files:** `devflow/checkpoint.py`, `tests/test_checkpoint.py`,
`tests/test_checkpoint_cli.py`.

**Action:** ordinary push; handle rejection/non-fast-forward; query
`git ls-remote`; compare actual remote HEAD with local manifest commit; classify
`confirm_success`/`partial_success`/`unknown`; never force.

**Tests:** bare remote push; non-fast-forward rejection; remote advanced;
remote missing; simulated unknown/unavailable; remote HEAD mismatch; no force
option.

### Task 5 — Resume read-only discovery

**Files:** `devflow/resume.py`, `tests/test_resume.py`.

**Action:** identity/issue; remote branch candidates; actual remote HEAD;
manifest at tip/historical commit; doc SHA reachability; live Issue vs manifest
drift; PR/check evidence staleness; local-only work; owner/handoff state;
recommended stage. No checkout/commit/push.

**Tests:** fresh clone; multiple branch candidates; renamed branch with explicit
pointer; no branch; missing manifest; invalid/unsupported manifest; historical
manifest selection; unreachable docs; stale review; remote HEAD moved/diverged;
Issue drift; local-only work; no old chat.

### Task 6 — Handoff/ownership

**Files:** `devflow/resume.py` (or `handoff.py` if evidence requires),
`tests/test_handoff.py`.

**Action:** verify live assignee/manifest owner/current actor; offer/accept/
reject/conflict; explicit takeover; shared-account session distinction; no auto
claim.

**Tests:** offer without assignee change; accept with authorized owner update;
reject; different actor; same actor different session; stale owner; multiple
candidates; conflict stops.

### Task 7 — Skill

**Files:** `skills/devflow-checkpoint-resume/SKILL.md` and references; shared
`checkpoint-recovery.md`; `tests/test_skill_contracts.py`.

**Action:** implement portable frontmatter, four modes, stop/handoff/progress,
and links. Do not duplicate shared rules.

**Acceptance:** static contract tests pass; checkpoint/resume/handoff refer to
the same revision terms; no live-state duplication.

### Task 8 — Behavior scenarios

**Files:** `tests/skill_scenarios/checkpoint-*.md` and evidence.

**Action:** run fresh-context scenarios for normal checkpoint, unpushed work,
push rejection/unknown, tracker failure, fresh clone, missing/invalid manifest,
unreachable docs, stale evidence, owner/handoff conflict, multiple branches,
malicious text, local-only work, completed-task retention.

**Acceptance:** recorded prompts/results/rubrics and unverified limits; no real
host/GitHub claim.

### Task 9 — Real Git integration suite

**Files:** tests using temporary repositories and bare remotes.

**Action:** exercise actual commit/push/ls-remote/fetch/clone; no network
GitHub. Use only temp directories; no user repository or global config.

**Acceptance:** reproducible local test suite; cleanup own temp dirs.

### Task 10 — Docs/status/evidence

**Action:** update README both languages, roadmap, design status, implementation
evidence, Issue snapshot. Do not claim A01–A28 or real E2E.

### Task 11 — Real GitHub/clean-host E2E

**Deferred to Issue #6.** Requires separate test-repository and write
authorization. Do not start under Issue #4.

## 5. Test strategy

| Layer | What it proves | How |
|---|---|---|
| Static/unit | Schema, path, SHA, redaction, outcome/error classification | Python stdlib tests, no network |
| Temp Git integration | Real commit/push/ls-remote/fetch/clone behavior | Temporary local repos + bare remote |
| Fresh-clone resume | Recovery without old chat/local state | Separate temp clone + read-only resume |
| Behavior | Skill routing/stop/authorization decisions | Fresh Agent contexts, recorded rubric |
| Real GitHub/clean host | Actual remote/host behavior | Issue #6, separate authorization |

No mock is claimed as real GitHub platform acceptance.

## 6. Acceptance criteria for the slice

- A normal checkpoint creates CHK and a separate manifest commit, pushes, and
  verifies actual remote HEAD.
- Unrelated dirty/untracked work is not staged; sensitive paths stop.
- Commit/push/tracker authorizations are independent and explicit.
- Push rejection/unknown and tracker failure report the durable boundary.
- A fresh clone can recover issue/branch/manifest/docs/recovery summary/remote
  HEAD without old chat.
- A missing/invalid/unsupported manifest blocks recovery claims.
- Unreachable docs and stale review/validation are reported.
- Owner/handoff conflicts stop; no auto takeover.
- Multiple branch candidates are listed; no automatic merge/choice.
- No live state is duplicated in the manifest; no second state store.
- No database, queue, scheduler, controller, or general Git/GitHub wrapper.
- A01–A28 statuses unchanged.

## 7. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Manifest becomes a second state store | Strict field inventory; no live tracker fields; schema validation |
| SHA self-reference | Separate CHK and manifest commits; manifest never records own SHA |
| Tool becomes a general Git CLI | Fixed subcommands/operations; no arbitrary shell/options |
| Resume mutates worktree | Read-only by default; no checkout/claim/push; explicit new auth for workspace |
| Owner conflict/data loss | Single-owner declaration; pre/post reads; stop on conflict; no force |
| Push appears successful but remote differs | Always `ls-remote`; report actual remote HEAD |
| Stale evidence is mistaken for current | SHA-bound review/validation; stale detection; no completion claim |
| Deleted recovery point | Explicit warning; no deletion without authorization |
| Sensitive data in public manifest | Path/secret scan; size limits; redaction |
| Behavior tests overclaimed | Separate static/temp-Git/behavior/E2E evidence; record unverified |

## 8. Rollback

Additive Skill/tool/docs change:

1. Revert the new `devflow-checkpoint-resume` Skill and references.
2. Revert `devflow/manifest.py`, `checkpoint.py`, `resume.py`, CLI wiring, and
   tests.
3. Revert `skills/_shared/references/checkpoint-recovery.md`.
4. Restore README/roadmap/design status text.
5. Preserve design/research history; mark superseded rather than delete.
6. Do not delete Task Manifests or user task branches as part of rollback.

No database migration or installation state is involved.

## 9. Review focus

- Does the schema stay minimal and historical?
- Are required/optional fields and unknown-version/malicious handling explicit?
- Is the checkpoint commit/manifest commit separation preserved?
- Are commit/push/tracker authorizations separate?
- Does resume remain read-only and avoid auto-claim/checkout?
- Are branch discovery, manifest selection, and remote HEAD vs recorded SHA
  distinguished?
- Are all partial-failure cases honest about the durable boundary?
- Is ownership a declaration, not a lock?
- Is evidence durability inherited correctly?
- Is the tool boundary minimal and not a general Git/GitHub wrapper?
- Are #5/#6 interfaces explicit and unimplemented here?
- Is no A01–A28 status silently upgraded?
