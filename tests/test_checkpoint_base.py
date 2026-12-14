from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from devflow.checkpoint import build_checkpoint_plan
from devflow.errors import DevflowError, REMOTE_HEAD_CHANGED

CONFIG = {
    "repository": {"id": "R_test", "full_name": "owner/repo", "integration_branch": "main"},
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


class CheckpointBaseTests(unittest.TestCase):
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
        self.git("commit", "-m", "seed", cwd=self.work)
        self.base = self.git("rev-parse", "HEAD", cwd=self.work)
        self.git("init", "--bare", str(self.bare))
        self.git("remote", "add", "origin", str(self.bare), cwd=self.work)
        self.git("push", "-u", "origin", "main", cwd=self.work)
        self.git("checkout", "-b", "devflow/4-task", cwd=self.work)
        self.commit_files({"task.txt": "task\n"}, "task")
        self.git("push", "-u", "origin", "devflow/4-task", cwd=self.work)
        self.head = self.git("rev-parse", "HEAD", cwd=self.work)

    def git(self, *args, cwd=None):
        proc = subprocess.run(
            ["git", "-C", str(cwd or self.work), *args],
            env=self.env,
            text=True,
            capture_output=True,
            check=False,
        )
        if proc.returncode:
            raise AssertionError("git %s failed: %s" % (" ".join(args), proc.stderr))
        return proc.stdout.strip()

    def commit_files(self, files, message):
        for name, content in files.items():
            path = self.work / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        self.git("add", "--all", cwd=self.work)
        self.git("commit", "-m", message, cwd=self.work)
        return self.git("rev-parse", "HEAD", cwd=self.work)

    def test_remote_advance_requires_expected_head_refresh(self):
        self.git("checkout", "main", cwd=self.work)
        self.commit_files({"base-update.txt": "update\n"}, "advance base")
        self.git("push", "origin", "main", cwd=self.work)
        self.git("checkout", "devflow/4-task", cwd=self.work)
        with self.assertRaises(DevflowError) as caught:
            build_checkpoint_plan(
                repo=self.work,
                config=CONFIG,
                issue=ISSUE,
                expected_identity=IDENTITY,
                remote="origin",
                selected_paths=["task.txt"],
                expected_remote_head=self.base,
                base_sha=self.base,
                actor="owner",
                allow_local_remote=True,
            )
        self.assertEqual(caught.exception.code, REMOTE_HEAD_CHANGED)

    def test_plan_rejects_stale_base_not_in_task_history(self):
        self.git("checkout", "main", cwd=self.work)
        other_base = self.commit_files({"other.txt": "other\n"}, "different base")
        self.git("checkout", "devflow/4-task", cwd=self.work)
        with self.assertRaises(DevflowError):
            build_checkpoint_plan(
                repo=self.work,
                config=CONFIG,
                issue=ISSUE,
                expected_identity=IDENTITY,
                remote="origin",
                selected_paths=["task.txt"],
                expected_remote_head=self.head,
                base_sha=other_base,
                actor="owner",
                allow_local_remote=True,
            )


if __name__ == "__main__":
    unittest.main()
