from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from devflow.apply import ApplyRequest, apply_checkpoint
from devflow.checkpoint import build_checkpoint_plan
from devflow.errors import DevflowError, GH_API_ERROR
from devflow.gitfacts import commit_paths
from devflow.issues import UpdateRequest, update_issue
from devflow.resume import build_resume_report
from tests.stateful import StatefulTransport
from tests.support import valid_config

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
RECOVERY = {
    "completed": ["implemented slice"],
    "remaining": ["review"],
    "blockers": [],
    "next": "run review",
}


class ApplyFixture(unittest.TestCase):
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
        self.git("init", "--bare", str(self.bare))
        self.git("remote", "add", "origin", str(self.bare), cwd=self.work)
        self.git("push", "-u", "origin", "main", cwd=self.work)
        self.git("checkout", "-b", "devflow/4-task", cwd=self.work)
        (self.work / "docs").mkdir()
        (self.work / "docs/design.md").write_text("design\n", encoding="utf-8")
        self.doc_sha = self.commit("design")
        self.git("push", "-u", "origin", "devflow/4-task", cwd=self.work)
        (self.work / "src").mkdir()
        (self.work / "src/a.py").write_text("value = 1\n", encoding="utf-8")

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

    def commit(self, message):
        self.git("add", "--all", cwd=self.work)
        self.git("commit", "-m", message, cwd=self.work)
        return self.git("rev-parse", "HEAD", cwd=self.work)

    def request(self, **overrides):
        arguments = {
            "mode": "local",
            "selected_paths": ["src/a.py"],
            "authorized_commit": True,
            "actor": "owner",
            "allow_local_remote": True,
            "recovery": RECOVERY,
            "documents": {"design": {"path": "docs/design.md", "sha": self.doc_sha}},
        }
        arguments.update(overrides)
        return ApplyRequest(**arguments)

    def apply(self, **overrides):
        return apply_checkpoint(
            repo=self.work,
            config=CONFIG,
            issue=ISSUE,
            expected_identity=IDENTITY,
            remote="origin",
            request=self.request(**overrides),
        )

    def plan(self, **overrides):
        arguments = {
            "repo": self.work,
            "config": CONFIG,
            "issue": ISSUE,
            "expected_identity": IDENTITY,
            "remote": "origin",
            "selected_paths": [],
            "expected_remote_head": self.git("ls-remote", "origin", "refs/heads/devflow/4-task").split()[0],
            "base_sha": self.git("ls-remote", "origin", "refs/heads/main").split()[0],
            "allow_empty_selected": True,
            "actor": "owner",
            "allow_local_remote": True,
        }
        arguments.update(overrides)
        return build_checkpoint_plan(**arguments)


class CheckpointApplyTests(ApplyFixture):
    def test_local_checkpoint_creates_separate_code_and_manifest_commits(self):
        head_before = self.git("rev-parse", "HEAD")
        report = self.apply(code_message="checkpoint code", manifest_message="checkpoint manifest")
        self.assertEqual(report["outcome"], "confirmed_success")
        self.assertEqual(report["durable_boundary"], "local")
        self.assertTrue(report["writes"]["commit"])
        self.assertFalse(report["writes"]["push"])
        self.assertNotEqual(report["checkpoint_sha"], report["manifest_commit"])
        self.assertEqual(report["manifest_commit"], self.git("rev-parse", "HEAD"))
        self.assertEqual(report["checkpoint_sha"], self.git("rev-parse", "HEAD~1"))
        self.assertEqual(self.git("rev-parse", "HEAD~2"), head_before)
        code_paths = {row["path"] for row in commit_paths(self.work, report["checkpoint_sha"])}
        self.assertIn("src/a.py", code_paths)
        manifest = json.loads((self.work / "docs/devflow/tasks/4/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["checkpoint"]["recorded_sha"], report["checkpoint_sha"])
        self.assertEqual(manifest["recovery"], RECOVERY)

    def test_existing_head_can_be_used_without_empty_commit(self):
        self.commit("already committed work")
        head = self.git("rev-parse", "HEAD")
        report = self.apply(
            selected_paths=[],
            use_existing_head=True,
            documents={"design": {"path": "docs/design.md", "sha": head}},
        )
        self.assertEqual(report["outcome"], "confirmed_success")
        self.assertEqual(report["checkpoint_sha"], head)
        self.assertEqual(report["manifest_commit"], self.git("rev-parse", "HEAD"))

    def test_manifest_only_preserves_recorded_checkpoint(self):
        local = self.apply()
        recorded = local["checkpoint_sha"]
        manifest_commit = local["manifest_commit"]
        changed = {"completed": ["implemented", "local checkpoint"], "remaining": ["review"], "blockers": [], "next": "run review"}
        report = self.apply(
            mode="manifest_only",
            selected_paths=[],
            recovery=changed,
            documents=None,
        )
        self.assertEqual(report["outcome"], "confirmed_success")
        self.assertEqual(report["checkpoint_sha"], recorded)
        self.assertNotEqual(report["manifest_commit"], manifest_commit)
        manifest = json.loads((self.work / "docs/devflow/tasks/4/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["checkpoint"]["recorded_sha"], recorded)
        self.assertEqual(manifest["recovery"], changed)

    def test_manifest_failure_after_code_commit_is_partial(self):
        with patch("devflow.apply._write_and_commit_manifest", side_effect=DevflowError("WRITE_FAILED", "injected", {})):
            report = self.apply()
        self.assertEqual(report["outcome"], "partial_success")
        self.assertEqual(report["durable_boundary"], "code_only")
        self.assertIsNone(report["manifest_commit"])
        self.assertIsNotNone(report["checkpoint_sha"])
        self.assertFalse(report["claims"]["remote_recovery"])

    def test_push_mode_verifies_remote_head(self):
        local = self.apply()
        digest = self.plan()["outgoing"]["push"]["digest"]
        expected = self.git("ls-remote", "origin", "refs/heads/devflow/4-task").split()[0]
        report = apply_checkpoint(
            repo=self.work,
            config=CONFIG,
            issue=ISSUE,
            expected_identity=IDENTITY,
            remote="origin",
            request=self.request(
                mode="push",
                selected_paths=[],
                authorized_commit=False,
                authorized_push=True,
                expected_remote_head=expected,
                approved_outgoing_digest=digest,
            ),
        )
        self.assertEqual(report["outcome"], "confirmed_success")
        self.assertEqual(report["durable_boundary"], "remote")
        self.assertEqual(report["remote"]["actual_post_push_head"], local["manifest_commit"])
        self.assertTrue(report["claims"]["remote_recovery"])

    def test_push_unknown_but_actual_remote_accepted_is_durable(self):
        local = self.apply()
        digest = self.plan()["outgoing"]["push"]["digest"]
        expected = self.git("ls-remote", "origin", "refs/heads/devflow/4-task").split()[0]
        from devflow import apply as apply_module

        actual_push = apply_module.push_explicit

        def fake_push(*args, **kwargs):
            result = actual_push(*args, **kwargs)
            result["status"] = "push_unknown"
            return result

        with patch("devflow.apply.push_explicit", side_effect=fake_push):
            report = apply_checkpoint(
                repo=self.work,
                config=CONFIG,
                issue=ISSUE,
                expected_identity=IDENTITY,
                remote="origin",
                request=self.request(
                    mode="push",
                    selected_paths=[],
                    authorized_commit=False,
                    authorized_push=True,
                    expected_remote_head=expected,
                    approved_outgoing_digest=digest,
                ),
            )
        self.assertEqual(report["outcome"], "confirmed_success")
        self.assertEqual(report["durable_boundary"], "remote")
        self.assertEqual(report["remote"]["actual_post_push_head"], local["manifest_commit"])

    def test_push_rejection_is_reported_without_claim(self):
        local = self.apply()
        digest = self.plan()["outgoing"]["push"]["digest"]
        stale_expected = self.git("rev-parse", "HEAD~3")
        report = apply_checkpoint(
            repo=self.work,
            config=CONFIG,
            issue=ISSUE,
            expected_identity=IDENTITY,
            remote="origin",
            request=self.request(
                mode="push",
                selected_paths=[],
                authorized_commit=False,
                authorized_push=True,
                expected_remote_head=stale_expected,
                approved_outgoing_digest=digest,
            ),
        )
        self.assertEqual(report["outcome"], "confirmed_failure")
        self.assertEqual(report["durable_boundary"], "local")
        self.assertFalse(report["claims"]["remote_recovery"])
        self.assertEqual(report["remote"]["actual_post_push_head"], self.git("ls-remote", "origin", "refs/heads/devflow/4-task").split()[0])
        self.assertEqual(local["manifest_commit"], self.git("rev-parse", "HEAD"))

    def test_tracker_failure_after_remote_checkpoint_is_reported_not_erased(self):
        self.apply()
        transport = StatefulTransport()
        config = valid_config()
        with patch.object(
            transport,
            "update_issue",
            side_effect=DevflowError(GH_API_ERROR, "injected tracker failure", {"status": 503}),
        ):
            report = update_issue(
                transport,
                transport.identity(),
                config,
                UpdateRequest(issue_number=42, snapshot="- Status: In progress", authorized=True),
            )
        self.assertIn(report["outcome"], {"confirmed_failure", "unknown", "partial_success"})
        self.assertFalse(report["verified"])

    def test_new_remote_branch_push_uses_base_relative_range(self):
        self.git("push", "origin", "--delete", "devflow/4-task", cwd=self.work)
        local = self.apply()
        plan = build_checkpoint_plan(
            repo=self.work,
            config=CONFIG,
            issue=ISSUE,
            expected_identity=IDENTITY,
            remote="origin",
            selected_paths=[],
            base_sha=self.git("ls-remote", "origin", "refs/heads/main").split()[0],
            allow_empty_selected=True,
            actor="owner",
            allow_local_remote=True,
        )
        self.assertIsNone(plan["remote"]["actual_remote_head_at_plan"])
        report = apply_checkpoint(
            repo=self.work,
            config=CONFIG,
            issue=ISSUE,
            expected_identity=IDENTITY,
            remote="origin",
            request=self.request(
                mode="push",
                selected_paths=[],
                authorized_commit=False,
                authorized_push=True,
                expected_remote_head=None,
                expect_new_remote_branch=True,
                approved_outgoing_digest=plan["outgoing"]["push"]["digest"],
            ),
        )
        self.assertEqual(report["outcome"], "confirmed_success")
        self.assertEqual(report["durable_boundary"], "remote")
        self.assertEqual(report["remote"]["actual_post_push_head"], local["manifest_commit"])

    def test_unsafe_git_side_effect_blocks_apply(self):
        self.git("config", "diff.external", "/bin/false", cwd=self.work)
        with self.assertRaises(DevflowError) as caught:
            self.apply()
        self.assertEqual(caught.exception.code, "GIT_SIDE_EFFECT")

    def test_remote_mode_without_digest_stops_at_local_boundary(self):
        expected = self.git("ls-remote", "origin", "refs/heads/devflow/4-task").split()[0]
        local = self.apply(
            mode="remote",
            authorized_push=True,
            expected_remote_head=expected,
            approved_outgoing_digest=None,
        )
        self.assertEqual(local["outcome"], "partial_success")
        self.assertEqual(local["durable_boundary"], "local")
        self.assertFalse(local["writes"]["push"])
        self.assertEqual(local["error"]["code"], "OUTGOING_RANGE_UNAPPROVED")
        digest = local["error"]["detail"]["digest"]
        report = apply_checkpoint(
            repo=self.work,
            config=CONFIG,
            issue=ISSUE,
            expected_identity=IDENTITY,
            remote="origin",
            request=self.request(
                mode="push",
                selected_paths=[],
                authorized_commit=False,
                authorized_push=True,
                expected_remote_head=expected,
                approved_outgoing_digest=digest,
            ),
        )
        self.assertEqual(report["outcome"], "confirmed_success")
        self.assertEqual(report["durable_boundary"], "remote")

    def test_same_actor_different_agent_handoff_persists_in_manifest_only(self):
        local = self.apply()
        handoff = {
            "from_actor": "owner",
            "from_agent": "agent-a",
            "to_actor": "owner",
            "to_agent": "agent-b",
            "to_session": "session-b",
            "state": "accept_pending_persistence",
            "requested_at": local["checkpoint_sha"] and "2026-12-14T00:00:00Z",
        }
        # The existing manifest owner must carry the matching agent/session.
        manifest_path = self.work / "docs/devflow/tasks/4/manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["owner"]["agent"] = "agent-a"
        manifest["owner"]["session"] = "session-a"
        manifest["handoff"] = handoff
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        self.git("add", "docs/devflow/tasks/4/manifest.json", cwd=self.work)
        self.git("commit", "-m", "pending handoff", cwd=self.work)
        self.git("push", cwd=self.work)
        report = self.apply(
            mode="manifest_only",
            selected_paths=[],
            actor="owner",
            agent="agent-b",
            session="session-b",
            handoff_authorized=True,
            handoff=handoff,
            documents=None,
        )
        self.assertEqual(report["outcome"], "confirmed_success")
        persisted = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(persisted["handoff"]["state"], "persisted")
        self.assertEqual(persisted["owner"]["agent"], "agent-b")
        self.assertEqual(persisted["checkpoint"]["recorded_sha"], local["checkpoint_sha"])


class FreshCloneRecoveryTests(ApplyFixture):
    def test_custom_locator_is_recoverable_from_remote(self):
        local = self.apply(
            manifest_path="docs/custom/manifest.json",
            manifest_locator_path="docs/devflow/tasks/4/manifest.path",
            documents={"design": {"path": "docs/design.md", "sha": self.doc_sha}},
        )
        digest = self.plan(
            manifest_path="docs/custom/manifest.json",
        )["outgoing"]["push"]["digest"]
        expected = self.git("ls-remote", "origin", "refs/heads/devflow/4-task").split()[0]
        pushed = apply_checkpoint(
            repo=self.work,
            config=CONFIG,
            issue=ISSUE,
            expected_identity=IDENTITY,
            remote="origin",
            request=self.request(
                mode="push",
                selected_paths=[],
                authorized_commit=False,
                authorized_push=True,
                expected_remote_head=expected,
                approved_outgoing_digest=digest,
            ),
        )
        self.assertEqual(pushed["durable_boundary"], "remote")
        clone = self.root / "custom-clone"
        self.git("clone", "--quiet", "--branch", "main", str(self.bare), str(clone), cwd=self.root)
        report = build_resume_report(
            repo=clone,
            repository={"id": "R_test", "node_id": "R_test", "full_name": "owner/repo"},
            issue={**ISSUE, "snapshot": RECOVERY},
            remote="origin",
            branch_pattern="devflow/<issue-number>-<slug>",
            docs_root="docs/devflow/tasks",
            current_actor="owner",
            integration_branch="main",
            fetch_authorized=True,
            fetch_ref="refs/devflow/fetch/issue-4-custom",
            allow_local_remote=True,
        )
        self.assertEqual(report["manifest"]["path"], "docs/custom/manifest.json")
        self.assertEqual(report["manifest"]["source"], "locator")
        self.assertTrue(report["claims"]["remote_recovery"])
        self.assertEqual(report["manifest"]["recorded_checkpoint_sha"], local["checkpoint_sha"])

    def test_fresh_clone_recovers_only_remote_persisted_context(self):
        local = self.apply()
        digest = self.plan()["outgoing"]["push"]["digest"]
        expected = self.git("ls-remote", "origin", "refs/heads/devflow/4-task").split()[0]
        pushed = apply_checkpoint(
            repo=self.work,
            config=CONFIG,
            issue=ISSUE,
            expected_identity=IDENTITY,
            remote="origin",
            request=self.request(
                mode="push",
                selected_paths=[],
                authorized_commit=False,
                authorized_push=True,
                expected_remote_head=expected,
                approved_outgoing_digest=digest,
            ),
        )
        self.assertEqual(pushed["durable_boundary"], "remote")
        clone = self.root / "fresh-clone"
        self.git("clone", "--quiet", "--branch", "main", str(self.bare), str(clone), cwd=self.root)
        report = build_resume_report(
            repo=clone,
            repository={"id": "R_test", "node_id": "R_test", "full_name": "owner/repo"},
            issue={**ISSUE, "snapshot": RECOVERY},
            remote="origin",
            branch_pattern="devflow/<issue-number>-<slug>",
            docs_root="docs/devflow/tasks",
            current_actor="owner",
            integration_branch="main",
            fetch_authorized=True,
            fetch_ref="refs/devflow/fetch/issue-4",
            allow_local_remote=True,
        )
        self.assertTrue(report["claims"]["remote_recovery"])
        self.assertEqual(report["manifest"]["recorded_checkpoint_sha"], local["checkpoint_sha"])
        self.assertEqual(report["manifest"]["recovery"], RECOVERY)
        self.assertEqual(report["documents"]["design"]["path"], "docs/design.md")
        self.assertEqual(report["documents"]["design"]["sha"], self.doc_sha)
        self.assertTrue(report["documents"]["design"]["remote_recoverable_confirmed"])


if __name__ == "__main__":
    unittest.main()
