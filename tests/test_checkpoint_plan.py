from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from devflow.checkpoint import build_checkpoint_plan
from devflow.errors import DevflowError, INDEX_CONFLICT, OUTGOING_RANGE_UNAPPROVED, PATH_INVALID

CONFIG = {
    "repository": {
        "id": "R_test",
        "full_name": "owner/repo",
        "integration_branch": "main",
        "task_branch_pattern": "devflow/<issue-number>-<slug>",
    },
    "docs": {"root": "docs/devflow/tasks"},
}
IDENTITY = {
    "repository_id": "R_test",
    "repository_full_name": "owner/repo",
    "issue_number": 4,
    "issue_node_id": "I_test",
}
ISSUE = {
    "number": 4,
    "node_id": "I_test",
    "lifecycle": {"state": "In progress"},
    "assignees": [{"login": "owner"}],
}


class CheckpointPlanTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.work = self.root / "work"
        self.bare = self.root / "remote.git"
        self.home = self.root / "home"
        self.home.mkdir()
        self.env = {
            **os.environ,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_TERMINAL_PROMPT": "0",
            "HOME": str(self.home),
        }
        self.git("init", "-b", "main", str(self.work), cwd=self.root)
        self.git("config", "user.name", "Test User", cwd=self.work)
        self.git("config", "user.email", "test@example.invalid", cwd=self.work)
        (self.work / "seed.txt").write_text("seed\n", encoding="utf-8")
        self.git("add", "--all", cwd=self.work)
        self.base = self.commit("seed")
        self.git("init", "--bare", str(self.bare))
        self.git("remote", "add", "origin", str(self.bare), cwd=self.work)
        self.git("push", "-u", "origin", "main", cwd=self.work)
        self.git("checkout", "-b", "devflow/4-task", cwd=self.work)
        (self.work / "tasks").mkdir()
        (self.work / "tasks" / "plan.md").write_text("plan\n", encoding="utf-8")
        (self.work / "notes.txt").write_text("notes\n", encoding="utf-8")
        self.commit("task work")
        self.git("push", "-u", "origin", "devflow/4-task", cwd=self.work)

    def git(self, *args: str, cwd: Path | None = None) -> str:
        target = cwd or self.work
        proc = subprocess.run(
            ["git", "-C", str(target), *args],
            env=self.env,
            text=True,
            capture_output=True,
            check=False,
        )
        if proc.returncode:
            raise AssertionError("git %s failed: %s" % (" ".join(args), proc.stderr))
        return proc.stdout.strip()

    def commit(self, message: str) -> str:
        self.git("add", "--all", cwd=self.work)
        self.git("commit", "-m", message, cwd=self.work)
        return self.git("rev-parse", "HEAD", cwd=self.work)

    def plan(self, **overrides):
        arguments = {
            "repo": self.work,
            "config": CONFIG,
            "issue": ISSUE,
            "expected_identity": IDENTITY,
            "remote": "origin",
            "selected_paths": ["tasks/plan.md"],
            "base_sha": self.base,
            "actor": "owner",
            "allow_local_remote": True,
        }
        arguments.update(overrides)
        return build_checkpoint_plan(**arguments)

    def test_plan_is_read_only_and_reports_outgoing_range(self):
        head_before = self.git("rev-parse", "HEAD")
        report = self.plan()
        self.assertFalse(report["write_performed"])
        self.assertEqual(report["durable_boundary"], "none")
        self.assertEqual(report["outgoing"]["history"]["count"], 1)
        self.assertEqual(report["outgoing"]["push"]["count"], 0)
        self.assertEqual(report["outgoing"]["already_pushed"]["count"], 1)
        self.assertIn("notes.txt", report["outgoing"]["unselected_paths_in_history"])
        self.assertFalse(report["outgoing"]["approved"])
        self.assertEqual(self.git("rev-parse", "HEAD"), head_before)

    def test_wrong_approved_digest_fails_closed(self):
        with self.assertRaises(DevflowError) as caught:
            self.plan(approved_outgoing_digest="0" * 64)
        self.assertEqual(caught.exception.code, OUTGOING_RANGE_UNAPPROVED)

    def test_unrelated_staged_path_blocks(self):
        (self.work / "other.md").write_text("other\n", encoding="utf-8")
        self.git("add", "other.md", cwd=self.work)
        with self.assertRaises(DevflowError) as caught:
            self.plan()
        self.assertEqual(caught.exception.code, INDEX_CONFLICT)

    def test_manifest_cannot_be_part_of_selected_checkpoint_paths(self):
        with self.assertRaises(DevflowError) as caught:
            self.plan(selected_paths=["tasks/plan.md"], manifest_path="tasks/plan.md")
        self.assertEqual(caught.exception.code, PATH_INVALID)

    def test_detached_head_is_refused(self):
        self.git("checkout", "--detach", cwd=self.work)
        with self.assertRaises(DevflowError) as caught:
            self.plan()
        self.assertEqual(caught.exception.code, "CAPABILITY_MISSING")

    def test_sensitive_selected_file_is_refused(self):
        (self.work / ".env").write_text("TOKEN=value\n", encoding="utf-8")
        self.git("add", ".env", cwd=self.work)
        self.commit("env fixture")
        with self.assertRaises(DevflowError) as caught:
            self.plan(selected_paths=[".env"])
        self.assertEqual(caught.exception.code, PATH_INVALID)

    def test_integration_branch_is_refused(self):
        self.git("checkout", "main", cwd=self.work)
        with self.assertRaises(DevflowError) as caught:
            self.plan(selected_paths=["tasks/plan.md"])
        self.assertEqual(caught.exception.code, "BRANCH_NOT_TASK")

    def test_non_task_branch_requires_explicit_exception(self):
        self.git("checkout", "-b", "feature/wrong", cwd=self.work)
        with self.assertRaises(DevflowError) as caught:
            self.plan(selected_paths=["tasks/plan.md"])
        self.assertEqual(caught.exception.code, "BRANCH_NOT_TASK")
        report = self.plan(
            selected_paths=["tasks/plan.md"],
            authorized_branch_exception=True,
        )
        self.assertTrue(report["ok"])

    def test_subdirectory_worktree_is_refused(self):
        (self.work / "nested").mkdir()
        with self.assertRaises(DevflowError) as caught:
            self.plan(repo=self.work / "nested")
        self.assertEqual(caught.exception.code, "WORKTREE_INVALID")

    def test_push_range_excludes_already_pushed_commits(self):
        (self.work / "tasks/plan.md").write_text("plan v2\n", encoding="utf-8")
        new_head = self.commit("second task commit")
        report = self.plan(expected_remote_head=self.git("rev-parse", "refs/remotes/origin/devflow/4-task", cwd=self.work))
        self.assertEqual(report["outgoing"]["history"]["count"], 2)
        self.assertEqual(report["outgoing"]["already_pushed"]["count"], 1)
        self.assertEqual(report["outgoing"]["push"]["count"], 1)
        self.assertEqual(report["outgoing"]["push"]["commits"], [new_head])
        self.assertNotEqual(report["outgoing"]["push"]["digest"], report["outgoing"]["history"]["digest"])


if __name__ == "__main__":
    unittest.main()
