from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from devflow.errors import DevflowError, PATH_INVALID
from devflow.gitfacts import (
    commit_paths,
    discover_manifest_path,
    discover_task_branches,
    index_paths,
    local_head,
    object_type,
    outgoing_commits,
    path_at_commit,
    ref_contains_commit,
    remote_head,
    status_porcelain,
    symbolic_branch,
    validate_selected_files,
)


class GitFixture:
    def __init__(self, root: str):
        self.root = Path(root)
        self.env = {
            **os.environ,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_TERMINAL_PROMPT": "0",
            "HOME": str(self.root / "home"),
        }

    def git(self, *args: str, cwd: Path | None = None) -> str:
        target = cwd or self.root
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

    def init_repo(self, path: Path) -> None:
        path.mkdir(parents=True, exist_ok=True)
        self.git("init", "-b", "main", str(path))
        self.git("config", "user.name", "Test User", cwd=path)
        self.git("config", "user.email", "test@example.invalid", cwd=path)
        self.git("config", "commit.gpgsign", "false", cwd=path)

    def commit(self, path: Path, message: str) -> str:
        self.git("add", "--all", cwd=path)
        self.git("commit", "-m", message, cwd=path)
        return self.git("rev-parse", "HEAD", cwd=path)


class GitFactsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.fixture = GitFixture(self.temp.name)
        self.work = Path(self.temp.name) / "work"
        self.bare = Path(self.temp.name) / "remote.git"
        self.fixture.init_repo(self.work)
        (self.work / "seed.txt").write_text("seed\n", encoding="utf-8")
        self.base = self.fixture.commit(self.work, "seed")
        self.fixture.git("init", "--bare", str(self.bare))
        self.fixture.git("remote", "add", "origin", str(self.bare), cwd=self.work)
        self.fixture.git("push", "-u", "origin", "main", cwd=self.work)

    def test_real_git_head_status_index_and_paths(self):
        self.assertEqual(local_head(self.work), self.base)
        self.assertEqual(symbolic_branch(self.work), "main")
        (self.work / "new.txt").write_text("new\n", encoding="utf-8")
        self.assertEqual(status_porcelain(self.work)[0]["path"], "new.txt")
        self.fixture.git("add", "new.txt", cwd=self.work)
        self.assertEqual(index_paths(self.work)[0]["path"], "new.txt")
        self.assertEqual(validate_selected_files(self.work, ["new.txt"]), ["new.txt"])
        self.assertEqual(commit_paths(self.work, self.base), [{"status": "A", "path": "seed.txt"}])
        self.assertTrue(path_at_commit(self.work, self.base, "seed.txt")["path_resolves_at_sha"])

    def test_symlink_escape_is_rejected(self):
        outside = Path(self.temp.name) / "outside"
        outside.write_text("no\n", encoding="utf-8")
        (self.work / "escape.txt").symlink_to(outside)
        with self.assertRaises(DevflowError) as caught:
            validate_selected_files(self.work, ["escape.txt"])
        self.assertEqual(caught.exception.code, PATH_INVALID)

    def test_real_bare_remote_head_and_containment(self):
        self.assertEqual(remote_head(self.work, "origin", "main"), self.base)
        self.assertEqual(object_type(self.work, self.base), "commit")
        self.assertTrue(ref_contains_commit(self.work, self.base, self.base))
        self.assertEqual(outgoing_commits(self.work, self.base, local_head(self.work)), [])

    def test_branch_pattern_uses_configured_prefix(self):
        self.fixture.git("checkout", "-b", "devflow/4-alpha", cwd=self.work)
        self.fixture.git("push", "-u", "origin", "devflow/4-alpha", cwd=self.work)
        self.fixture.git("checkout", "-b", "feature/4-unrelated", cwd=self.work)
        self.fixture.git("push", "-u", "origin", "feature/4-unrelated", cwd=self.work)
        candidates = discover_task_branches(self.work, "origin", 4, "devflow/<issue-number>-<slug>")
        self.assertEqual([entry["branch"] for entry in candidates], ["devflow/4-alpha"])

    def test_manifest_discovery_reads_committed_default_path(self):
        path = self.work / "docs/devflow/tasks/4/manifest.json"
        path.parent.mkdir(parents=True)
        path.write_text("{}\n", encoding="utf-8")
        commit = self.fixture.commit(self.work, "add manifest")
        found = discover_manifest_path(self.work, commit, "docs/devflow/tasks", 4)
        self.assertEqual(found["path"], "docs/devflow/tasks/4/manifest.json")
        self.assertFalse(found["historical"])


if __name__ == "__main__":
    unittest.main()
