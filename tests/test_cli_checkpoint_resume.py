from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from devflow.cli import main
from devflow.transport import AuthEvidence


class FakeTransport:
    def __init__(self):
        self.calls = []

    def rest_get(self, path, params=None):
        self.calls.append(("rest_get", path, params))
        if path == "/repos/owner/repo/issues/4":
            return {
                "number": 4,
                "node_id": "I_test",
                "state": "open",
                "title": "Issue 4",
                "html_url": "https://github.com/owner/repo/issues/4",
                "repository_url": "https://api.github.com/repos/owner/repo",
                "updated_at": "2026-12-14T00:00:00Z",
                "labels": [],
                "assignees": [{"login": "owner"}],
                "body": "## Current snapshot\n\nCompleted: checkpoint\nRemaining: review\nBlockers: none\nNext: run review\n",
            }
        raise AssertionError("unexpected rest_get: %s" % path)

    def repository_node(self, node_id):
        self.calls.append(("repository_node", node_id))
        return {
            "node": {
                "id": "R_test",
                "databaseId": 1,
                "nameWithOwner": "owner/repo",
                "defaultBranchRef": {"name": "main"},
                "visibility": "private",
                "hasIssuesEnabled": True,
            }
        }

    def auth_evidence(self):
        return AuthEvidence(method="oauth", actor="owner")


class CheckpointResumeCliTests(unittest.TestCase):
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
        (self.work / ".devflow").mkdir()
        (self.work / ".devflow/config.json").write_text(
            json.dumps(
                {
                    "schema": "devflow.project/v1",
                    "repository": {
                        "id": "R_test",
                        "full_name": "owner/repo",
                        "integration_branch": "main",
                        "task_branch_pattern": "devflow/<issue-number>-<slug>",
                    },
                    "docs": {"root": "docs/devflow/tasks"},
                    "lifecycle_authority": "native_status",
                    "classification": {"mode": "native_fields", "risk_field": "Risk"},
                    "board": {"tier": "native"},
                    "providers": {"design": "native", "implement": "native", "review": "native"},
                }
            ),
            encoding="utf-8",
        )
        (self.work / "seed.txt").write_text("seed\n", encoding="utf-8")
        self.git("add", "--all", cwd=self.work)
        self.git("commit", "-m", "seed", cwd=self.work)
        self.git("init", "--bare", str(self.bare))
        self.git("remote", "add", "origin", str(self.bare), cwd=self.work)
        self.git("push", "-u", "origin", "main", cwd=self.work)
        self.git("checkout", "-b", "devflow/4-task", cwd=self.work)
        self.checkpoint_sha = self.commit_files({"docs/design.md": "design\n"}, "checkpoint")
        self.write_manifest()
        self.git("push", "-u", "origin", "devflow/4-task", cwd=self.work)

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

    def write_manifest(self):
        manifest = {
            "schema": "devflow.task-manifest/v1",
            "task": {
                "repository_id": "R_test",
                "repository_full_name": "owner/repo",
                "issue_number": 4,
                "issue_node_id": "I_test",
            },
            "owner": {"actor": "owner", "claimed_at": "2026-12-14T00:00:00Z"},
            "checkpoint": {
                "branch": "devflow/4-task",
                "base": "main",
                "recorded_sha": self.checkpoint_sha,
                "verified_at": "2026-12-14T00:00:00Z",
            },
            "documents": {"design": {"path": "docs/design.md", "sha": self.checkpoint_sha}},
            "recovery": {
                "completed": ["checkpoint"],
                "remaining": ["review"],
                "blockers": [],
                "next": "run review",
            },
        }
        self.commit_files(
            {"docs/devflow/tasks/4/manifest.json": json.dumps(manifest, indent=2) + "\n"},
            "manifest",
        )

    def run_cli(self, argv):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer), patch("devflow.cli.GhTransport", FakeTransport):
            code = main(argv)
        return code, json.loads(buffer.getvalue())

    def test_resume_cli_emits_read_only_report(self):
        code, report = self.run_cli(
            [
                "resume",
                "--repo-root", str(self.work),
                "--issue", "4",
                "--remote", "origin",
                "--actor", "owner",
                "--allow-local-remote",
                "--json",
            ]
        )
        self.assertEqual(code, 0)
        self.assertEqual(report["mode"], "resume_read_only")
        self.assertFalse(report["writes"]["checkout"])
        self.assertFalse(report["claims"]["remote_recovery"])
        self.assertEqual(report["manifest"]["path"], "docs/devflow/tasks/4/manifest.json")
        self.assertEqual(report["manifest"]["head_state"], "HEAD_MATCH")

    def test_declared_actor_cannot_impersonate_authenticated_actor(self):
        code, report = self.run_cli(
            [
                "resume",
                "--repo-root", str(self.work),
                "--issue", "4",
                "--remote", "origin",
                "--actor", "other",
                "--allow-local-remote",
                "--json",
            ]
        )
        self.assertEqual(code, 3)
        self.assertEqual(report["error"]["code"], "IDENTITY_MISMATCH")

    def test_checkpoint_manifest_only_mode_is_normalized(self):
        with patch("devflow.cli.apply_checkpoint") as apply, patch("devflow.cli._human_checkpoint_apply", return_value="ok"):
            apply.return_value = {"outcome": "confirmed_success", "mode": "checkpoint_apply", "ok": True}
            code, report = self.run_cli(
                [
                    "checkpoint",
                    "--apply",
                    "--mode", "manifest-only",
                    "--repo-root", str(self.work),
                    "--issue", "4",
                    "--remote", "origin",
                    "--actor", "owner",
                    "--allow-empty-selected",
                    "--json",
                ]
            )
        self.assertEqual(code, 0, report)
        self.assertEqual(apply.call_args.kwargs["request"].mode, "manifest_only")

    def test_checkpoint_push_mode_does_not_require_empty_selection_flag(self):
        with patch("devflow.cli.apply_checkpoint") as apply, patch("devflow.cli._human_checkpoint_apply", return_value="ok"):
            apply.return_value = {"outcome": "confirmed_success", "mode": "checkpoint_apply", "ok": True}
            code, report = self.run_cli(
                [
                    "checkpoint",
                    "--apply",
                    "--mode", "push",
                    "--repo-root", str(self.work),
                    "--issue", "4",
                    "--remote", "origin",
                    "--actor", "owner",
                    "--expected-remote-head", "a" * 40,
                    "--authorize-push",
                    "--approved-outgoing-digest", "b" * 64,
                    "--json",
                ]
            )
        self.assertEqual(code, 0, report)
        self.assertEqual(apply.call_args.kwargs["request"].mode, "push")

    def test_checkpoint_cli_plan_does_not_write(self):
        (self.work / "docs/design.md").write_text("changed\n", encoding="utf-8")
        head_before = self.git("rev-parse", "HEAD")
        code, report = self.run_cli(
            [
                "checkpoint",
                "--plan",
                "--repo-root", str(self.work),
                "--issue", "4",
                "--remote", "origin",
                "--path", "docs/design.md",
                "--actor", "owner",
                "--authorize-commit",
                "--allow-local-remote",
                "--json",
            ]
        )
        self.assertEqual(code, 0, report)
        self.assertFalse(report["write_performed"])
        self.assertEqual(report["durable_boundary"], "none")
        self.assertEqual(self.git("rev-parse", "HEAD"), head_before)


if __name__ == "__main__":
    unittest.main()
