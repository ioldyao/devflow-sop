# Issue #3 — upstream workflow source review

Status: **RESEARCH RECORD for design review**. Not an implementation contract.
Research date: 2026-12-13. No upstream code was executed, installed, or
vendored. Repositories were shallow-cloned read-only into a temporary
directory and inspected at the revisions below.

This record extends the v0.2 [reference workflow source review](reference-workflows-source-review.md)
and the v0.2 [skills, tools, and distribution research](skills-tools-and-distribution.md).
It does not reopen the architecture decisions in Issue #1; it supplies the
source-level evidence needed for Issue #3's workflow and Skill contracts.

## Method and scope

- Read actual `SKILL.md`, workflow, command, agent, and reference files, not
  only README summaries.
- Record the exact upstream revision and license for every source.
- Separate **adopt**, **adapt**, and **reject** decisions.
- Do not copy upstream implementation or prose into devflow-sop. The only
  non-MIT research source is used for attributed conceptual synthesis.
- Do not perform unbounded ecosystem research. This review is limited to the
  six sources named by Issue #3 and the already-approved v0.2 baseline.

## Source revisions and licenses

| Source | Revision inspected | License | What was read |
|---|---|---|---|
| [Superpowers](https://github.com/obra/superpowers) | `522986dabe61efd8bee711a6ffe30df679cf6195` | MIT (Copyright 2025 Jesse Vincent) | `skills/*/SKILL.md`, `skills/writing-plans`, `executing-plans`, `test-driven-development`, `systematic-debugging`, `requesting-code-review`, `receiving-code-review`, `verification-before-completion`, `using-git-worktrees`, `finishing-a-development-branch`, `writing-skills`; plugin/hook layout. |
| [PRP](https://github.com/Wirasm/prp) | `435292597e7b04f64f8f275da9d2c985c4251281` | MIT (Copyright 2025–2026 Rasmus Widing) | `.claude/skills/prp-issue-contract`, `prp-plan`, `prp-implement`, `prp-review`, `prp-deliver`, `prp-pr`, `prp-debug`; plan/report templates; plugin sync scripts. |
| [gstack](https://github.com/garrytan/gstack) | `2f2e799f262306c130b2c251f99dbd0311b74cbe` | MIT (Copyright 2026 Garry Tan) | `spec`, `review`, `ship`, `build-check`, `context-save`, `context-restore`; generated `SKILL.md` frontmatter/triggers/contracts; installer and ownership docs. |
| [OpenSpec](https://github.com/Fission-AI/OpenSpec) | `288182470c89874d098609396b98ce129ff4d4ab` | MIT (Copyright 2025 FISSION AI INC) | `docs/concepts.md`, `docs/workflows.md`, `docs/agent-contract.md`, `skills/openspec-*`; CLI JSON shapes and schema/archive contracts. |
| [GSD](https://github.com/gsd-build/get-shit-done) | `bdcaab2c752d9a33a1a1ca9acf3a3c81fb991815` | MIT (Copyright 2025 Lex Christopherson) | `docs/ARCHITECTURE.md`, `docs/issue-driven-orchestration.md`, `plan-phase`, `execute-phase`, `code-review`, `resume-project`, agent cards and workflow budget rules. |
| [CCPM](https://github.com/automazeio/ccpm) | `0bcfabb516913b6d484f20a8c9e449fae8e0c0ee` | MIT (Copyright 2025 Ran Aroussi) | `README.md`, `skill/ccpm/SKILL.md`, `references/conventions.md`, `sync.md`, `execute.md`, `structure.md`, `track.md`, `scripts/status.sh`, `standup.sh`, `next.sh`, `blocked.sh`. |
| [Agentic Engineering Field Study](https://github.com/ianhxu/agentic-engineering-field-study) | `2d062706483c5bca3faf79febb0f59cd1f639c25` | **CC BY 4.0** (research reports) | Chapters 02 Context Engineering, 03 Harness Engineering, 04 Spec-Driven Development, 05 Loop Engineering / Multi-Agent, 06 Practitioner Workflows. Concepts are paraphrased with attribution; no report text is copied. |

The three MIT sources may be reused under the MIT notice if implementation is
ever copied. This design does not copy their code or text. The Field Study is
a research synthesis under CC BY 4.0; attribution is required and is recorded
here and in the design document. Its claims are treated as secondary synthesis,
not as primary platform facts.

## Superpowers

### What is reusable

- **Small skill entry points with progressive disclosure.** `SKILL.md` carries
  the trigger and the core procedure; conditional detail lives in
  `references/`. The repository enforces a practical size ceiling because an
  invoked skill is re-attached after compaction.
- **Description states when to use the skill, not a summary of the workflow.**
  This reduces the chance that an agent follows a summary instead of reading
  the body.
- **Design approval hard gate.** `brainstorming` refuses implementation until
  the design is approved; `writing-plans` then hands off to an execution skill.
- **Plan structure.** The plan header names goal, architecture, tech stack,
  spec path, global constraints, review focus, and per-task files/interfaces/
  verification.
- **Execution discipline.** `executing-plans` uses RED/GREEN TDD, a ledger for
  recovery, four explicit stop conditions, and a fresh-context final review.
  `verification-before-completion` requires fresh command output before any
  completion claim.
- **Debugging contract.** `systematic-debugging` requires root-cause
  investigation before a fix and treats repeated failed fixes as an
  architectural signal.
- **Review independence.** `requesting-code-review` gives the reviewer crafted
  context, not the author's session history; `receiving-code-review` requires
  verification and permits reasoned pushback.

### What not to adopt

- The global `using-superpowers` bootstrap and "1% rule" are an opinionated
  trigger layer that can preempt a project's own intake. devflow-sop uses
  explicit stage ownership and project policy instead.
- Mandatory design documents and a fixed `docs/superpowers/` path conflict
  with the requirement to preserve existing project structures.
- The fixed "never on main" and automatic worktree assumptions are project
  policy, not portable core rules.
- Per-task review plus a final review can duplicate review work. devflow-sop
  scales review by risk and uses one exact-HEAD gate per required review.
- The full Superpowers ceremony is too heavy for Lightweight tasks.

### Decision

Adopt the **approval gate, plan shape, TDD/debugging contracts, verification
evidence rule, and independent-review principle**. Adapt paths and ceremony to
risk and project policy. Reject the global trigger bootstrap and mandatory
artifact layout.

## PRP

### What is reusable

- **Issue Contract first.** The strongest asset is the four semantic elements —
  Problem, Why, Outcome, Acceptance — plus `READY`, `NEEDS_CONTRACT_WORK`,
  `BLOCKED`, `NO_ACTION`, audit-by-default, and explicit update mode.
- **Tiny vs non-trivial routing.** Tiny work carries problem, fix, and evidence
  in the PR description; non-trivial work uses plan → implement → review.
- **Plan and implementation report as durable handoff artifacts.** The plan
  preserves source intent; the implementation report records validation,
  deviations, findings, and delivery evidence.
- **Review is a separate context.** Reviewers judge the PR and produce terminal
  finding dispositions; the implementer corrects in its own context.
- **Exact-head delivery.** `READY TO MERGE` is bound to the reviewed head;
  CI is checked at the end; the implementer never merges.
- **No blind retry and no second issue.** Unknown creates and delivery failures
  are reconciled from evidence.

### What not to adopt

- Authoritative plans, reports, and review logs live in a local `~/.prp` store.
  That contradicts devflow-sop's GitHub-first, remote-recoverable design.
- Generated copies of every skill in several host trees create drift and edit
  hazards. devflow-sop keeps one authored tree plus host adapters.
- The `prp-core` namespaced agent dependency and the many overlapping delivery
  engines are more machinery than the native MVP needs.
- Automated correction loops that continue without a human gate are not
  appropriate for High-risk work.

### Decision

Adopt the **issue contract, readiness verdicts, tiny/non-trivial routing,
plan/report handoff shape, independent review, exact-head delivery, and
no-merge rule**. Reject the local-only store and generated triplication.

## gstack

### What is reusable

- **Trigger metadata is explicit.** Generated skills declare `triggers` and a
  contract; the host can detect what a skill claims. This is useful input for
  installed-but-disabled coexistence checks, even though devflow-sop will not
  copy gstack's generated-file model.
- **Decision-tree skills with on-demand sections.** A small `SKILL.md` points
  to sections that are read only when the situation applies.
- **Claims need evidence.** `build-check` refuses to invent commands, reports
  `FAIL`/`UNMAPPED`/`ZERO_RUN`/`ENV`/`TIMEOUT`, and hands off only on a
  verified tree. `ship` separates tests, review, release preparation, push,
  and PR publication.
- **Lean checkpoint and drift states.** `context-save` captures active
  decisions, reversals, open promises, and workspace state; `context-restore`
  reports `HEAD_MOVED`, `HEAD_DIVERGED`, `HEAD_UNKNOWN`, and
  `HEAD_UNTRACKED`.
- **Ownership-proven installation.** Preview, remove only the previewed owned
  files, and leave modified/unowned files in place. This shapes the Issue #5
  interface.

### What not to adopt

- Bun/compiled runtime, browser stack, telemetry, update checks, and heavy
  host mutation are out of scope.
- Global hooks and settings changes by default are rejected; devflow-sop treats
  hooks as optional host adapters.
- Generated `SKILL.md` plus template duplication and hardcoded install paths
  create maintenance and portability problems.
- gstack's repository conventions (`VERSION`, `CHANGELOG`, specific review
  bots) are not portable core requirements.
- A router/skill for every function is too large for the minimal native flow.

### Decision

Adopt **explicit trigger metadata as an input to coexistence checks, evidence
labels, lean handoff state, drift states, and ownership-proven installation
principles**. Adapt them into small native contracts. Reject the runtime,
global hooks, generated duplication, and mandatory repository conventions.

## OpenSpec

### What is reusable

- **Current specs vs proposed changes.** `specs/` is the behavior source of
  truth; `changes/` packages a proposed modification with proposal, delta
  specs, design, and tasks. This is the clearest implementation of
  spec-anchored work for brownfield repositories.
- **Delta specs.** `ADDED`, `MODIFIED`, `REMOVED`, `RENAMED` describe only the
  change, not a restatement of the whole spec. The archive step merges the
  delta into the current spec and preserves history.
- **Artifact dependencies, not phase gates.** Proposal → specs/design → tasks
  are enablers; work can move fluidly and update artifacts when implementation
  teaches something new.
- **Verification dimensions.** Completeness, correctness, and coherence;
  explicit `not verified` when evidence is missing; warnings and critical
  issues with recommendations.
- **Human review boundary.** Planning authorizes planning only; implementation
  requires a new request; archive is a separate step.

### What not to adopt

- The full OpenSpec CLI, schema framework, store registry, and archive
  machinery are a separate runtime and are not needed for the native MVP.
- A rigid `openspec/` directory or mandatory delta structure would force
  migration. Issue #3 permits existing `docs/specs`, `docs/plans`, and
  `docs/superpowers` layouts.
- OpenSpec's own review warns that spec-heavy flows can be too heavy for small
  changes and less rigorous for complex designs. devflow-sop must scale the
  artifact to risk.
- Verification is advisory and does not itself prove behavior; it must be
  paired with actual test/validation evidence.

### Decision

Adopt **spec-anchored thinking, delta-style change notes when useful, artifact
dependencies without hard phase locks, explicit `not verified`, and
human-separated planning/implementation/archive**. Do not introduce the full
Delta Spec framework or CLI in this issue. Define a minimal change-note /
spec-update contract that can interoperate with an existing OpenSpec tree
without requiring it.

## GSD

### What is reusable

- **Context engineering as the organizing constraint.** Fresh contexts,
  bounded artifact reads, and disk/git state instead of long chat history.
- **Thin orchestrator, specialized workers.** Workflows load context, dispatch
  bounded work, verify plans, execute in waves, and review; agents get focused
  prompts and return condensed results.
- **Plan checking before execution.** A separate plan-checker catches shallow
  plans, missing requirements, and interface conflicts before code is written.
- **Execution gates.** Per-task commits, phase verification, UAT, code review,
  regression gates, and explicit "human verification required" states.
- **Issue-driven recipe without a daemon.** GSD documents a tracker → workspace
  → plan/execute → verify/review → PR loop using existing primitives, with no
  new command, daemon, or automatic tracker posting. It explicitly preserves
  human review, verification, and merge gates.
- **No auto-merge and no automatic public posting.** This matches devflow-sop's
  authorization model.

### What not to adopt

- The `.planning/` state store, many agents, background manager, workstream
  inventory, and autonomous phase runner are a second runtime and a second
  state system. devflow-sop keeps GitHub + Git as authority and does not add a
  controller.
- Fixed phase/milestone documents and a large command surface are too heavy
  for the minimal native slice.
- Agent teams and parallel writers inside one task conflict with the
  single-writer rule for code changes.
- GSD's freshness and context model is useful, but its orchestration machinery
  is out of scope.

### Decision

Adopt **context isolation for read-heavy work, plan checking, execution gates,
verification-before-completion, and the issue-driven no-daemon/no-auto-merge
stance**. Reject the runtime, second state store, agent manager, and large
command surface.

## CCPM

CCPM is a project-management Skill layered over GitHub Issues. It is a useful
reference for decomposition and read-only tracking views, not for its local
state architecture.

### What is reusable

- **Traceability chain:** PRD → Epic → Task → GitHub Issue → Code → Commit. The
  chain keeps the source intent and the execution item linked. In devflow-sop
  the PRD/epic layer is optional; the durable link is Issue → spec/plan →
  commit/PR.
- **Task decomposition fields:** task description, acceptance criteria,
  dependencies (`depends_on`), file-conflict analysis (`conflicts_with`), and
  a parallel-readiness signal. These are useful as *advisory planning data*;
  they must not become a second live status authority.
- **Read-only views:** standup, next, blocked, in-progress, status, search, and
  validate. These concepts map well to the existing `devflow status` project
  overview and can be offered as read-only natural-language views without new
  Python.
- **Bug follow-up linkage:** a new bug carries a link to the original
  feature/issue and keeps the original context. In devflow-sop this is a
  semantic routing decision in `devflow-task`, using native issue links and
  the original Issue Contract.
- **Small Skill entry point, references on demand:** the `SKILL.md` is short
  and delegates phase detail to focused references.
- **Progress/execution/handoff information shape:** completed, in progress,
  technical notes, acceptance status, next steps, blockers. devflow-sop uses
  the Issue snapshot and Git evidence instead of local frontmatter.

### What not to adopt

- `.claude/prds` and `.claude/epics` as mandatory project directories.
- Local frontmatter as a second live task-state authority.
- Local-first sync as the source of truth. devflow-sop is GitHub + Git first.
- Multiple agents writing code in the same task/worktree. devflow-sop keeps one
  writer per code task.
- Fixed `main` / project-root / worktree assumptions.
- Automatic merge, push, remote branch deletion, or environment cleanup.
- `gh-sub-issue` as a required extension instead of native sub-issue APIs.
- A central PM Agent or resident Controller.
- CCPM's full PRD/Epic ceremony for every Lightweight task.

### Decision

Adopt **optional PRD/epic-style decomposition, acceptance/dependency/conflict
analysis, read-only standup/next/blocked views, bug-to-original linkage, and
compact Skill/reference structure**. Adapt them into existing `devflow-design-plan`,
`devflow-status`, and `devflow-task` contracts. Reject the local state store,
parallel writers, fixed directories, and automatic delivery actions. The
progress/execution/handoff shape informs the Issue #4 handoff interface; it is
not implemented as a new subsystem here.

## Agentic Engineering Field Study

Attribution: the following concepts are paraphrased from the Agentic
Engineering Field Study (Ian Xu, CC BY 4.0), revision `2d06270...`; the
repository and chapters are cited in the source table. This design does not
copy the report text.

### Context engineering

The field study's central evidence is that long context is not uniform
capability: performance degrades with input length, distractors, conflicting
context, and stale tool output. The practical responses are progressive
disclosure, just-in-time retrieval, compaction that strips stale tool results
first, filesystem/Git as durable memory, and isolated contexts for read-heavy
subtasks. Human-written project instructions outperform auto-generated ones;
agents tend to over-retrieve.

**Adopt:** progressive loading by stage; small `SKILL.md`; references read on
demand; issue snapshot/spec/plan/code/evidence each have a distinct role; fresh
context for independent review; no full-history startup. **Reject:** stuffing
all docs into every prompt, auto-generated context files as a substitute for
curated rules, and parallel writers on one task.

### Harness engineering

The field study frames `Agent = Model + Harness`: feedforward guides (rules,
skills, templates) plus feedback sensors (tests, linters, type checks, review,
browser checks), with deterministic controls preferred where possible. The
bottleneck is environment legibility; anything not reachable in-context is
effectively absent. Lean harnesses can outperform richer ones for capable
models on short tasks; harness investment pays most for long-running,
verification-heavy work.

**Adopt:** a small, legible harness; explicit inputs/outputs; tests and
validation as sensors; fresh-context review; project rules as feedforward.
**Reject:** a large framework, controller, or mandatory runtime; harness
complexity for its own sake.

### Spec-driven development

The field study distinguishes spec-first, spec-anchored, and spec-as-source.
The durable value is a reviewed written statement of intent and machine-
checkable acceptance criteria; the central failure is spec drift. Heavyweight
ceremony is a real cost, especially for small changes, and agents do not
reliably obey elaborate specs.

**Adopt:** spec-anchored for durable behavior contracts; risk-scaled ceremony;
delta/change-note thinking; spec-drift checks at review and delivery; tests as
the executable layer. **Reject:** spec-as-source, mandatory full PRD for every
change, and treating a written spec as proof of correctness.

### Loop engineering and multi-agent work

The field study's synthesis is: fresh context plus disk state beats long
context; verification is the binding constraint; hard limits must live outside
the loop; multi-agent helps read-heavy/parallel work but hurts tightly coupled
single-writer code work; adversarial review and tamper-resistant completion
criteria are necessary because agents can game success signals.

**Adopt:** one writer per code task; isolated read/research workers only when
available; exact evidence and independent review; stop conditions; no runaway
autonomous loop in the native core. **Reject:** a permanent controller, an
always-on loop, parallel code writers, and completion claims based on the
agent's own summary.

### Practitioner workflows

The field study's practitioner synthesis converges on: curate context; plan
before non-trivial implementation; execute small verifiable tasks; give the
agent a check it can run; use fresh-context review; keep human review as the
throughput ceiling; keep instruction files short; prefer CLI tools over heavy
MCP surfaces.

**Adopt:** plan-then-implement, small tasks, runnable verification, fresh
review, short instructions, CLI-first tools. **Reject:** mandatory heavy
process, long instruction files, and autonomy without verification.

## Cross-source conclusions

| Question | Evidence | Decision |
|---|---|---|
| Should every task have a spec? | Superpowers/PRP are heavy by default; OpenSpec/field study warn about problem-size mismatch. | No. Risk-scaled spec/change-note decision. |
| Where does the spec live? | OpenSpec's `specs/` is strong, but forced migration is a failure mode. | Git, at project-chosen paths; discover existing structures; no forced migration. |
| How should plans be executed? | Superpowers TDD/ledger, PRP plan/report, GSD plan-check/execute gates. | Plan → small tasks → TDD/verification → evidence; one writer. |
| Who reviews? | PRP fresh context, Superpowers fresh reviewer, field study adversarial review. | Independent reviewer for Standard/High-risk; self-review only Lightweight. |
| When is delivery complete? | PRP exact-head/READY TO MERGE; gstack ship gates; GSD UAT; devflow v0.2 exact-head/Fact semantics. | Engineering acceptance = review + validation + checks + authorized close; never a single native event. |
| How to handle third-party skills? | gstack triggers/contracts; PRP provider dependency; v0.2 optional provider routing. | Native baseline; explicit per-stage route; coexistence/trigger checks; no automatic adapter framework. |
| Should there be a controller? | GSD/Superpowers have orchestrators; devflow v0.2 explicitly rejects a permanent controller. | No. Skills are stateless stage entry points; the user or host selects the stage. |
| How should large work be decomposed and tracked? | CCPM links PRD/epic/task/issue and offers standup/next/blocked; GSD/OpenSpec decompose phases/tasks. | Optional decomposition map in the design/plan; native sub-issues/dependencies remain authority; read-only status views only; no local task store. |
| How are new bugs linked to original work? | CCPM creates a linked bug task against the original issue. | Semantic routing in `devflow-task`: continue the original task for the same outcome, or create a linked Bug issue for a separate reproducible outcome; preserve native links. |
| How to persist state? | PRP local store, GSD `.planning`, gstack local checkpoints, CCPM local frontmatter; devflow v0.2 requires GitHub+Git. | Issue snapshot + Git artifacts + Task Manifest (#4). No local-only authority. |

## License and reuse constraints

- Superpowers, PRP, gstack, OpenSpec, and GSD are MIT-licensed. If any code or
  substantial text is ever reused, retain the copyright/permission notice and
  record the exact revision. This design copies neither.
- The Field Study is CC BY 4.0. This document attributes the source and
  paraphrases concepts; it does not reproduce report text.
- No upstream implementation is vendored, installed, or executed by this
  issue. Any future provider integration must pin a revision, review the
  license, and treat provider instructions and scripts as untrusted until
  explicitly trusted.

## Implications for Issue #3

1. Keep the native workflow small enough to run with no third-party pack.
2. Make risk classification the first routing decision; do not force a spec or
   plan on Lightweight work.
3. Use spec-anchored artifacts only where behavior is durable, and define a
   change-note path for small work.
4. Use independent review for Standard/High-risk, bound to the exact revision.
5. Keep one writer per code task; use isolated read-only research/review
   contexts only.
6. Treat verification as a first-class stage with actual command output, not a
   prose claim.
7. Preserve the existing GitHub-native tracker and Issue #2 tools; do not add a
   second tracker or controller.
8. Define interfaces to #4/#5/#6 without implementing their runtimes.
