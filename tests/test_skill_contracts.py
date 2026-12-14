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
        implement = skill_text("devflow-implement")
        risk = (SHARED / "risk-matrix.md").read_text(encoding="utf-8")
        for marker in (
            "Lightweight has an explicit change",
            "Standard has an approved change note, short plan, or spec-plan",
            "High-risk has an approved design",
        ):
            with self.subTest(skill_marker=marker):
                self.assertIn(marker, implement)
        self.assertIn(
            "risk-appropriate approved change note, short plan, or spec-plan",
            risk,
        )
        self.assertIn("| Spec decision | Explicit change note |", risk)
        self.assertNotIn("Change note or none", risk)
        design = (ROOT / "docs" / "specs" / "issue-3-engineering-workflow-design.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("| Spec decision | Explicit change note |", design)
        self.assertNotIn("Change note or none", design)
        review = skill_text("devflow-review")
        self.assertIn("Standard approved change note, short plan, or spec-plan", review)
        self.assertIn("approved-contract SHA", review)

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
