# Roadmap — v0.2 approved

Status: APPROVED v0.2 roadmap (2026-12-13). Approved at review HEAD `716da60ce198e6ba8b5ccbeed086064638528ea7`. Dependency order, not live status. GitHub Issues record actual progress and ownership. No phase is implicitly authorized. The v0.1 roadmap is preserved at [history/v0.1/roadmap.md](history/v0.1/roadmap.md).

Current implementation note (2026-12-14): Issue #2 Slice A read-only and Slice B authorized lifecycle are implemented; D10 executed representative real-platform main paths. Issue #3 native workflow Skills are implemented and locally verified; final integration status is recorded in Issue #3 and PR #9. Real-host/GitHub E2E, installation, full A01–A28 acceptance, checkpoints/manifests, and the remaining phases are not complete. This note records progress; it does not change the dependency order or authorize other phases. See Issue #2, Issue #3, and PR #9. Issue #3: [design](specs/issue-3-engineering-workflow-design.md), [W1–W10 closure](specs/issue-3-design-closure-w1-w10.md), [L1–L6 closure](specs/issue-3-l1-l6-closure.md), [Skill contracts](specs/issue-3-skill-contracts.md), [implementation plan](plans/issue-3-implementation-plan.md), [acceptance plan](validation/issue-3-acceptance-plan.md), [behavior evidence](evidence/issue-3/behavior/README.md).

## MVP phases

1. **Foundation approval.** Finalize the v0.2 requirements, architecture, acceptance, and decisions. MIT license is recorded; continue the deterministic-tool language spike; obtain test-fixture authorization. No implementation.
2. **Native state and project setup.** Capability detection; issue status/type/fields/labels; dependencies and sub-issues; repository/project/compatible board and task-list capability levels; project configuration; project-level install skeleton; read-only status.
3. **Intake and lifecycle.** Issue creation, classification, readiness verdicts, duplicate/precondition checks, dependencies, basic sub-issues, native status transitions, and the issue body's human snapshot.
4. **Engineering loop.** Risk rubric; design/spec/plan; implementation; TDD; debugging; review and validation; finding disposition.
5. **Persistence and handoff.** Task Manifest; checkpoint commit/push and remote verification; resume from a fresh clone; drift detection; ownership transfer.
6. **Integration.** PR creation; CI/check binding; separate merge authorization; merge-fact verification; issue close (`Done`, `Not planned`, `Duplicate`).
7. **Distribution.** Installation Manifest; version pinning; doctor; idempotent upgrade; safe uninstall; optional Claude Code plugin packaging for user-level distribution.
8. **Validation.** Execute the applicable A01–A13 and A15–A28 scenarios on disposable fixtures, including the no-third-party native baseline and installed-but-disabled coexistence/trigger-conflict checks. Record exact host/CLI/model versions, capabilities, failures, limitations, and unexecuted scenarios. Publish compatibility evidence only for what was observed.

## Post-MVP

- Advanced Projects automation, views, and cross-repository aggregation.
- Additional hosts validated with evidence.
- Optional third-party provider invocation under the per-stage routing contract (installed-but-disabled coexistence is MVP).
- Release and deployment workflows.
- Optional auto-merge behind an explicit user-enabled policy.

## Dependencies and boundaries

- Phases 2–3 depend on foundation approval.
- Phase 4 depends on native state and intake.
- Phase 5 depends on the engineering contracts and Git checkpoint design.
- Phase 6 depends on review/validation and the Task Manifest.
- Phase 7 can start after the core contracts stabilize; it does not require every workflow phase to be complete.
- Phase 8 depends on implemented core and distribution.

The MVP is a complete vertical slice: native GitHub state, a basic board or compatible task-list capability, the engineering loop, remote checkpoint, review/validation, authorized integration and close, handoff/resume, and a safe install lifecycle. Advanced platform features are not part of the MVP.

## No implicit authorization

This roadmap is dependency guidance. It is not authorization to claim Issue #2–#6, implement code, create test repositories, write to remote systems, or change global environments. Each task requires its own scope and authorization.
