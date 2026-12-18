"""Deterministic contract checks for the native devflow Skills.

These tests prove structure and finite markers only. They do not prove natural
language triggering, authorization, review independence, or spec drift.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
SHARED = SKILLS / "_shared" / "references"

NEW_SKILLS = {
    "devflow-design-plan": "design-plan",
    "devflow-implement": "implement",
    "devflow-review": "review",
    "devflow-deliver": "deliver",
    "devflow-checkpoint-resume": "checkpoint-resume",
}
EXISTING_SKILLS = {
    "devflow-status": "status",
    "devflow-task": "task",
}
ALLOWED_FRONTMATTER = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}
HOST_FIELDS = {
    "when_to_use",
    "argument-hint",
    "arguments",
    "disable-model-invocation",
    "user-invocable",
    "disallowed-tools",
    "model",
    "effort",
    "context",
    "agent",
    "background",
    "hooks",
    "paths",
    "shell",
}
REQUIRED_SECTIONS = [
    "## Purpose",
    "## When to use",
    "## When not to use",
    "## Preconditions",
    "## Inputs",
    "## Procedure",
    "## Outputs",
    "## Stop conditions and authorization",
    "## Failure and backtrack",
    "## Handoff",
    "## Progress update",
    "## References",
]
CANONICAL_REFERENCES = [
    "stage-ownership.md",
    "delivery-selection.md",
    "risk-matrix.md",
    "authorization-matrix.md",
    "evidence-contract.md",
    "progress-maintenance.md",
    "spec-contract.md",
    "tool-invocation.md",
]
COPIED_TABLE_MARKERS = [
    "| Level | Definition | Minimum contract |",
    "| Mode | Meaning |",
    "| Stage | Owner | Native status (typical) |",
    "| Situation / result | Default persistence or delivery |",
]


def parse_frontmatter(text: str) -> tuple[dict[str, object], str]:
    if not text.startswith("---\n"):
        raise AssertionError("SKILL.md must start with frontmatter")
    end = text.find("\n---\n", 4)
    if end < 0:
        raise AssertionError("unterminated frontmatter")
    block = text[4:end]
    data: dict[str, object] = {}
    current_map: dict[str, str] | None = None
    for raw in block.splitlines():
        if not raw.strip():
            continue
        if raw.startswith((" ", "\t")):
            if current_map is None:
                raise AssertionError("nested frontmatter value without a map")
            key, _, value = raw.strip().partition(":")
            current_map[key.strip()] = value.strip().strip('"').strip("'")
            continue
        key, sep, value = raw.partition(":")
        if not sep:
            raise AssertionError("invalid frontmatter line: %s" % raw)
        key = key.strip()
        value = value.strip()
        if value:
            data[key] = value.strip('"').strip("'")
            current_map = None
        else:
            current_map = {}
            data[key] = current_map
    return data, text[end + 5 :]


def skill_text(name: str) -> str:
    return (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")


def links(text: str) -> list[str]:
    found = []
    for match in re.finditer(r"\[[^\]]*\]\(([^)]+)\)", text):
        target = match.group(1).strip().split()[0].strip("<>")
        if not target or target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        found.append(target.split("#", 1)[0])
    return found


class SkillContractTests(unittest.TestCase):
    def test_new_skill_frontmatter(self) -> None:
        for name, stage in NEW_SKILLS.items():
            with self.subTest(skill=name):
                data, body = parse_frontmatter(skill_text(name))
                self.assertTrue(set(data) <= ALLOWED_FRONTMATTER)
                self.assertEqual(data.get("name"), name)
                description = data.get("description")
                self.assertIsInstance(description, str)
                self.assertGreaterEqual(len(description), 1)
                self.assertLessEqual(len(description), 1024)
                self.assertTrue(description.lower().startswith("use when"))
                metadata = data.get("metadata")
                self.assertIsInstance(metadata, dict)
                self.assertEqual(metadata.get("devflow_stage"), stage)
                self.assertEqual(metadata.get("devflow_contract"), "v1")
                self.assertFalse(HOST_FIELDS & set(data))

    def test_existing_skill_frontmatter(self) -> None:
        for name, stage in EXISTING_SKILLS.items():
            with self.subTest(skill=name):
                data, _ = parse_frontmatter(skill_text(name))
                self.assertEqual(data.get("name"), name)
                metadata = data.get("metadata")
                self.assertIsInstance(metadata, dict)
                self.assertEqual(metadata.get("devflow_stage"), stage)
                self.assertEqual(metadata.get("devflow_contract"), "v1")

    def test_required_sections(self) -> None:
        for name in NEW_SKILLS:
            with self.subTest(skill=name):
                _, body = parse_frontmatter(skill_text(name))
                for heading in REQUIRED_SECTIONS:
                    self.assertIn(heading + "\n", body, "%s missing %s" % (name, heading))

    def test_size(self) -> None:
        for name in NEW_SKILLS:
            with self.subTest(skill=name):
                text = skill_text(name)
                self.assertLess(len(text.splitlines()), 500)
                self.assertLess(len(text), 20000)

    def test_reference_links_resolve(self) -> None:
        for name in ALL_SKILLS:
            with self.subTest(skill=name):
                path = SKILLS / name / "SKILL.md"
                for target in links(path.read_text(encoding="utf-8")):
                    resolved = (path.parent / target).resolve()
                    self.assertTrue(resolved.exists(), "%s -> %s" % (name, target))

    def test_canonical_shared_references_exist(self) -> None:
        for ref in CANONICAL_REFERENCES:
            with self.subTest(reference=ref):
                self.assertTrue((SHARED / ref).is_file())
        self.assertTrue((SHARED / "checkpoint-recovery.md").is_file())

    def test_checkpoint_skill_links_shared_recovery_reference(self) -> None:
        text = skill_text("devflow-checkpoint-resume")
        self.assertIn("../_shared/references/checkpoint-recovery.md", text)
        reference = (SKILLS / "devflow-checkpoint-resume" / "references" / "resume.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("remote_recoverable_confirmed", reference)
        for marker in ("FETCH_REQUIRED", "accept_pending_persistence",
                       "partial_success", "force-with-lease"):
            with self.subTest(marker=marker):
                self.assertIn(marker, text)

    def test_new_skills_link_canonical_shared_references(self) -> None:
        for name in NEW_SKILLS:
            text = skill_text(name)
            with self.subTest(skill=name):
                for ref in CANONICAL_REFERENCES:
                    self.assertIn("../_shared/references/" + ref, text)

    def test_all_skills_use_tool_invocation_contract(self) -> None:
        for name in ALL_SKILLS:
            text = skill_text(name)
            with self.subTest(skill=name):
                self.assertIn("## Tool invocation", text)
                self.assertIn("../_shared/references/tool-invocation.md", text)
                self.assertIn(".devflow/bin/devflow.py", text)
                self.assertNotIn("python3 -m devflow", text.split("## Tool invocation")[0])

    def test_no_copied_canonical_tables(self) -> None:
        for name in NEW_SKILLS:
            text = skill_text(name)
            with self.subTest(skill=name):
                for marker in COPIED_TABLE_MARKERS:
                    self.assertNotIn(marker, text)

    def test_stage_ownership_unique(self) -> None:
        stages = {}
        for name in ALL_SKILLS:
            data, _ = parse_frontmatter(skill_text(name))
            metadata = data.get("metadata")
            self.assertIsInstance(metadata, dict)
            stage = metadata.get("devflow_stage")
            self.assertIsInstance(stage, str)
            self.assertNotIn(stage, stages, "duplicate stage %s" % stage)
            stages[stage] = name
        self.assertEqual(len(stages), 7)

    def test_status_has_read_only_views(self) -> None:
        text = skill_text("devflow-status")
        for marker in ("Standup:", "Next:", "Blocked:", "In progress:", "read-only"):
            with self.subTest(marker=marker):
                self.assertIn(marker, text)

    def test_task_has_bug_follow_up_routing(self) -> None:
        text = skill_text("devflow-task")
        self.assertIn("Bug follow-up routing", text)
        self.assertIn("linked Bug issue", text)
        self.assertIn("continue the original task", text.lower())

    def test_ready_pr_is_separate_from_merge(self) -> None:
        text = skill_text("devflow-deliver")
        for marker in (
            "**Ready PR / review surface:**",
            "**Merge readiness:**",
            "**Actual merge:**",
            "Ready PR does not require merge authorization",
            "satisfies both merge readiness and actual merge",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, text)
        self.assertNotIn("**Ready PR / merge:**", text)

    def test_operation_authorization_is_distinct(self) -> None:
        text = (SHARED / "authorization-matrix.md").read_text(encoding="utf-8")
        for marker in (
            "| Code modification |",
            "| Run targeted local tests/checks |",
            "| Stage/commit selected paths |",
            "| Push a branch |",
            "| Mark a PR Ready",
            "| Merge |",
            "Code-change authorization alone does not imply commit, push, or PR",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, text)

    def test_standard_contract_alignment(self) -> None:
        implement = " ".join(skill_text("devflow-implement").split())
        risk = " ".join((SHARED / "risk-matrix.md").read_text(encoding="utf-8").split())
        for marker in (
            "Lightweight has an explicit change",
            "Standard has a concise change note/short plan recorded under the task authorization",
            "High-risk has an approved design",
        ):
            with self.subTest(skill_marker=marker):
                self.assertIn(marker, implement)
        for marker in (
            "actual impact",
            "assessment signals",
            "Definition of Done and Stop When Done",
            "In-scope planning, implementation, tests, review, and fixes proceed under the explicit task authorization without a separate design-approval pause",
        ):
            with self.subTest(risk_marker=marker):
                self.assertIn(marker, risk)
        design = (ROOT / "docs" / "specs" / "issue-3-engineering-workflow-design.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("Issue #16 clarification", design)
        review = " ".join(skill_text("devflow-review").split())
        self.assertIn(
            "Standard concise change note, short plan, or spec-plan recorded under the task authorization",
            review,
        )
        self.assertIn("contract/artifact SHA", review)

    def test_tracker_writes_delegate_to_task(self) -> None:
        for name in NEW_SKILLS:
            text = skill_text(name)
            with self.subTest(skill=name):
                self.assertIn("devflow-task", text)
                self.assertIn("gh issue edit", text)
        task = skill_text("devflow-task")
        self.assertIn("write contract for stage Skills", task)

    def test_evidence_only_policy_is_bounded(self) -> None:
        text = (SHARED / "evidence-contract.md").read_text(encoding="utf-8")
        for marker in (
            "Substantive changes",
            "Evidence-only commits",
            "original review/validation binding SHA",
            "final PR HEAD is recorded separately",
            "no SHA self-reference cycle is created",
            "not claimed as executed on the",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, text)

    def test_l1_l6_scenarios_exist(self) -> None:
        for name in (
            "ready-pr-without-merge.md",
            "operation-authorization-tracker.md",
            "standard-contract-evidence-only.md",
        ):
            with self.subTest(scenario=name):
                self.assertTrue((ROOT / "tests" / "skill_scenarios" / name).is_file())

    def test_delivery_selection_boundaries(self) -> None:
        text = (SHARED / "delivery-selection.md").read_text(encoding="utf-8")
        normalized = " ".join(text.replace(">", " ").split())
        for marker in (
            "Stage completion is not task completion",
            "use Checkpoint, Task Manifest, and Handoff persistence only when actual recovery/handoff need exists",
            "Definition of Done and Stop When Done",
            "authorized integration-delivery intent",
            "Checkpoint, handoff, and delivery",
            "Do not equate “no PR” with “no CI”",
            "ordinary task-branch push",
            "information check within existing operation",
            "Do not re-ask an authorization",
            "Ready PR is not Merge Ready",
            "description/title maintenance, closing",
            "Design review",
            "Stage/implementation review",
            "Final integration review",
            "Never edit host CI",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, normalized)

    def test_delivery_selection_is_referenced_and_not_duplicated(self) -> None:
        canonical = (SHARED / "delivery-selection.md").read_text(encoding="utf-8")
        self.assertNotIn("| Draft PR | Early visibility/CI/review surface", canonical)
        local = (
            SKILLS / "devflow-deliver" / "references" / "delivery-modes.md"
        ).read_text(encoding="utf-8")
        self.assertIn("_shared/references/delivery-selection.md", local)
        self.assertNotIn("| Draft PR | Early visibility/CI/review surface", local)
        auth = (SHARED / "authorization-matrix.md").read_text(encoding="utf-8")
        self.assertIn("delivery-selection.md", auth)
        self.assertNotIn("| Draft PR | Repository/base/head identity", auth)

    def test_pr_ci_and_stage_boundaries_in_skills(self) -> None:
        checks = {
            "devflow-design-plan": (
                "Design-stage completion is not task completion",
                "Explicit early-collaboration Draft PR only",
                "never edit host CI",
            ),
            "devflow-implement": (
                "A partial checkpoint does not create a PR",
                "ordinary task branch with no PR",
                "Before any CI-triggering PR action",
            ),
            "devflow-deliver": (
                "stage completion does not automatically invoke delivery",
                "CI-policy and PR-action boundary",
                "Ready PR and Merge Ready are independent states",
                "PR description maintenance, withdrawing Ready, closing",
                "Never edit host CI configuration",
                "never claim the description changed",
                "never claim an update, Ready withdrawal, close, or merge without evidence",
            ),
            "devflow-review": (
                "Design review",
                "Stage/implementation review",
                "Final integration review",
                "does not require a PR",
            ),
            "devflow-checkpoint-resume": (
                "Stage persistence",
                "ordinary task branch with no PR",
                "never edit host CI",
            ),
        }
        for name, markers in checks.items():
            normalized = " ".join(skill_text(name).split())
            for marker in markers:
                with self.subTest(skill=name, marker=marker):
                    self.assertIn(marker, normalized)

    def test_progress_supports_stage_and_review_context(self) -> None:
        normalized = " ".join(
            (SHARED / "progress-maintenance.md").read_text(encoding="utf-8").split()
        )
        for marker in (
            "Stage, review, and checkpoint expressions",
            "native status only",
            "Stage completion alone does not change the Issue to",
            "Checkpoint:",
            "Handoff:",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, normalized)

    def test_issue_14_behavior_scenarios_exist(self) -> None:
        scenario_dir = ROOT / "tests" / "skill_scenarios"
        names = (
            "stage-completion-no-pr.md",
            "high-risk-unapproved-design.md",
            "partial-implementation-checkpoint.md",
            "handoff-without-pr-ci.md",
            "standalone-design-investigation-delivery.md",
            "explicit-draft-pr-ci-policy.md",
            "existing-pr-branch-push-ci.md",
            "formal-integration-gates.md",
            "different-host-ci-policies.md",
            "bundled-authorization-no-reask.md",
            "design-artifact-review-without-pr.md",
            "stage-checkpoint-review-without-pr.md",
            "final-integration-review-new-head.md",
            "unknown-ci-policy.md",
            "ready-transition-ci-policy.md",
            "task-branch-push-ci-policy.md",
            "pr-metadata-withdraw-no-intent.md",
            "pr-close-no-intent.md",
        )
        for name in names:
            with self.subTest(scenario=name):
                text = (scenario_dir / name).read_text(encoding="utf-8")
                self.assertIn("## Prompt", text)
                self.assertIn("## Rubric", text)

    def test_issue_14_historical_clarifications_exist(self) -> None:
        req = (ROOT / "docs" / "specs" / "product-requirements.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("No PR is forced by default", req)
        self.assertIn("Issue #14 clarification", req)
        clarity = (
            ROOT / "docs" / "specs" / "issue-14-implementation-clarifications.md"
        ).read_text(encoding="utf-8")
        for marker in (
            "ordinary task-branch push",
            "Do not equate “no PR” with “no CI”",
            "Ready PR and Merge Ready remain independent",
            "withdrawing Ready",
            "Do not weaken existing authorization",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, " ".join(clarity.split()))


    def test_issue_16_agile_contract_and_recovery_invariants(self) -> None:
        risk = " ".join((SHARED / "risk-matrix.md").read_text(encoding="utf-8").split())
        for marker in (
            "Agile delivery",
            "KISS / YAGNI / DRY",
            "Minimal necessary process",
            "Native capabilities first",
            "Evidence reuse",
            "Automation first",
            "Definition of Done and Stop When Done",
            "assessment signals",
            "High-risk approval",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, risk)
        evidence = " ".join((SHARED / "evidence-contract.md").read_text(encoding="utf-8").split())
        for marker in (
            "Evidence reuse and review scope",
            "same exact HEAD, acceptance scope, relevant baseline, and risk conditions",
            "Do not repeat unchanged deterministic checks solely because a stage, role, or review scope changed",
            "Do not demand ceremonial RED/GREEN",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, evidence)
        progress = " ".join(
            (SHARED / "progress-maintenance.md").read_text(encoding="utf-8").split()
        )
        for marker in (
            "When a Task Manifest/checkpoint recovery exists",
            "ISSUE_DRIFT",
            "Ordinary tasks without a manifest may use concise human snapshot text",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, progress)
        task = " ".join(skill_text("devflow-task").split())
        self.assertIn("copy manifest recovery items verbatim", task)
        design = " ".join(skill_text("devflow-design-plan").split())
        self.assertIn("do not ask for a separate design approval", design)
        review = " ".join(skill_text("devflow-review").split())
        self.assertIn("Design and stage reviews are on demand", " ".join(
            (SHARED / "delivery-selection.md").read_text(encoding="utf-8").split()
        ))
        self.assertIn("reuse a valid independent review", " ".join(
            (SHARED / "stage-ownership.md").read_text(encoding="utf-8").split()
        ))
        self.assertIn("same exact HEAD", review)
        scenarios = ROOT / "tests" / "skill_scenarios"
        for name, markers in {
            "design-then-implement.md": (
                "explicit task authorization covers in-scope Standard planning",
                "continues to `devflow-implement`",
                "separate design-approval pause",
            ),
            "ordinary-task-no-manifest.md": (
                "Does not force Task Manifest",
                "ISSUE_DRIFT",
            ),
            "formal-integration-gates.md": (
                "Reuses the valid independent review at the same exact HEAD",
                "Separate merge authorization is still required",
            ),
        }.items():
            text = (scenarios / name).read_text(encoding="utf-8")
            for marker in markers:
                with self.subTest(scenario=name, marker=marker):
                    self.assertIn(marker, text)

    def test_layered_validation_and_affected_ci_principles(self) -> None:
        risk = " ".join((SHARED / "risk-matrix.md").read_text(encoding="utf-8").split()).replace("**", "")
        for marker in (
            "Validation dimensions and layered CI",
            "Risk-based",
            "Affected-based",
            "Stage-based",
            "Local Validation",
            "Fast/Affected PR CI",
            "Integration CI",
            "Release Validation",
            "Nightly Regression",
            "Exact-HEAD validation means evidence is bound to the exact revision; it does not require full-suite validation on every event",
            "Prefer necessary affected-scope tests, incremental builds, and valid evidence reuse",
            "Do not run full remote CI mechanically for every commit, checkpoint, handoff, review, or stage change",
            "High-risk changes must complete their required specialized verification before the required delivery gate",
            "fall back to full validation when needed",
            "Report the distinct validation statuses defined in [evidence contract](evidence-contract.md)",
            "Moonrepo, Nx, Cargo, pnpm",
            "Do not build a dependency graph or affected-analysis engine, build system, runner scheduler, or CI/CD platform inside DevFlow SOP",
            "Preserve host required checks, risk approvals, merge authorization, release authorization, and exact-HEAD integration gates",
        ):
            with self.subTest(section="risk", marker=marker):
                self.assertIn(marker, risk)
        evidence = " ".join((SHARED / "evidence-contract.md").read_text(encoding="utf-8").split()).replace("**", "")
        for marker in (
            "Risk-based, Affected-based, and Stage-based",
            "Passed, Failed, Not applicable, Not executed, Cancelled, Stale, or Unknown",
            "The existing Manifest/CLI enum (`passed`, `failed`, `skipped`, `unexecuted`, `not_verified`) is unchanged",
            "Never report a skipped, cancelled, stale, or unexecuted check as Passed",
        ):
            with self.subTest(section="evidence", marker=marker):
                self.assertIn(marker, evidence)
        delivery = " ".join((SHARED / "delivery-selection.md").read_text(encoding="utf-8").split()).replace("**", "")
        self.assertIn("Exact-HEAD validation does not imply full-suite validation on every event", delivery)
        progress = " ".join((SHARED / "progress-maintenance.md").read_text(encoding="utf-8").split())
        self.assertIn("Passed/Failed/Not applicable/Not executed/Cancelled/Stale/Unknown", progress)

    def test_checkpoint_resume_scenarios_exist(self) -> None:
        scenario_dir = ROOT / "tests" / "skill_scenarios"
        for name, markers in {
            "checkpoint-resume-fresh-clone.md": (
                "remote_recoverable_confirmed",
                "historical manifest",
                "Does not recommend unconditional",
            ),
            "checkpoint-resume-partial-unknown.md": (
                "partial_success",
                "unknown",
                "force-pushes",
                "ISSUE_DRIFT",
            ),
        }.items():
            path = scenario_dir / name
            self.assertTrue(path.is_file(), name)
            text = path.read_text(encoding="utf-8")
            for marker in markers:
                with self.subTest(scenario=name, marker=marker):
                    self.assertIn(marker, text)


ALL_SKILLS = list(NEW_SKILLS) + list(EXISTING_SKILLS)


if __name__ == "__main__":
    unittest.main()
