from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from devflow.apply import ApplyRequest, apply_checkpoint
from devflow import apply as apply_module
from devflow.checkpoint import build_checkpoint_plan
from devflow.errors import (
    DevflowError,
    GH_API_ERROR,
    GIT_SIDE_EFFECT,
    HANDOFF_CONFLICT,
    HANDOFF_PENDING,
    OFFLINE,
    RECOVERY_ARTIFACTS_UNREACHABLE,
    REMOTE_OBJECTS_UNREADABLE,
)
from devflow.gitfacts import commit_paths
from devflow.gitwrite import push_explicit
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
            "authorized_owner_declaration": True,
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

    def push_report(self, **overrides):
        expected = self.git("ls-remote", "origin", "refs/heads/devflow/4-task").split()[0]
        digest = self.plan()["outgoing"]["push"]["digest"]
        return self.apply(
            mode="push",
            selected_paths=[],
            authorized_commit=False,
            authorized_push=True,
            expected_remote_head=expected,
            approved_outgoing_digest=digest,
            **overrides,
        )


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
        self.assertIsNone(report["remote"]["push"]["error_class"])
        self.assertIsNone(report["steps"][0]["detail"])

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
            "branch": "devflow/4-task",
            "checkpoint_sha": local["checkpoint_sha"],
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
        self.assertEqual(report["handoff"]["persistence"], "local_only")
        self.assertFalse(report["claims"]["remote_recovery"])


class FreshCloneRecoveryTests(ApplyFixture):
    def test_custom_locator_is_recoverable_from_remote(self):
        local = self.apply(
            manifest_path="docs/custom/manifest.json",
            manifest_locator_path="docs/devflow/tasks/4/manifest.path",
            documents={"design": {"path": "docs/design.md", "sha": self.doc_sha}},
        )
        persisted_paths = {entry["path"] for entry in commit_paths(self.work, local["manifest_commit"])}
        self.assertEqual(
            persisted_paths,
            {"docs/custom/manifest.json", "docs/devflow/tasks/4/manifest.path"},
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


class SafetyContractTests(ApplyFixture):
    def valid_manifest_text(self, recorded_sha: str, documents: dict | None = None) -> str:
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
                "recorded_sha": recorded_sha,
                "verified_at": "2026-12-14T00:00:00Z",
            },
            "recovery": RECOVERY,
        }
        if documents:
            manifest["documents"] = documents
        return json.dumps(manifest, indent=2) + "\n"

    def pending_handoff(self) -> dict:
        local = self.apply()
        handoff = {
            "from_actor": "owner",
            "from_agent": "agent-a",
            "to_actor": "owner",
            "to_agent": "agent-b",
            "to_session": "session-b",
            "branch": "devflow/4-task",
            "checkpoint_sha": local["checkpoint_sha"],
            "state": "accept_pending_persistence",
            "requested_at": "2026-12-14T00:00:00Z",
        }
        manifest_path = self.work / "docs/devflow/tasks/4/manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["owner"]["agent"] = "agent-a"
        manifest["owner"]["session"] = "session-a"
        manifest["handoff"] = handoff
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        self.git("add", "docs/devflow/tasks/4/manifest.json", cwd=self.work)
        self.git("commit", "-m", "pending handoff", cwd=self.work)
        self.git("push", cwd=self.work)
        return {"handoff": handoff, "checkpoint_sha": local["checkpoint_sha"]}

    def test_push_without_complete_recovery_context_does_not_claim_recovery(self):
        manifest_path = self.work / "docs/devflow/tasks/4/manifest.json"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest = json.loads(self.valid_manifest_text(self.git("rev-parse", "HEAD", cwd=self.work)))
        manifest.pop("recovery")
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        self.git("add", "docs/devflow/tasks/4/manifest.json", cwd=self.work)
        self.git("commit", "-m", "manifest without recovery", cwd=self.work)
        report = self.push_report()
        self.assertEqual(report["durable_boundary"], "remote")
        self.assertTrue(report["claims"]["remote_checkpoint_durable"])
        self.assertFalse(report["claims"]["recovery_context_complete"])
        self.assertFalse(report["claims"]["remote_recovery"])
        self.assertIn("RECOVERY_CONTEXT_INSUFFICIENT", report["blockers"])

    def test_push_does_not_claim_recovery_for_unreachable_document(self):
        self.git("checkout", "-b", "spec-only", cwd=self.work)
        (self.work / "docs").mkdir(exist_ok=True)
        (self.work / "docs/spec.md").write_text("spec\n", encoding="utf-8")
        spec_sha = self.commit("side spec")
        self.git("checkout", "devflow/4-task", cwd=self.work)
        manifest_path = self.work / "docs/devflow/tasks/4/manifest.json"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(
            self.valid_manifest_text(
                self.git("rev-parse", "HEAD", cwd=self.work),
                documents={"spec": {"path": "docs/spec.md", "sha": spec_sha}},
            ),
            encoding="utf-8",
        )
        self.git("add", "docs/devflow/tasks/4/manifest.json", cwd=self.work)
        self.git("commit", "-m", "manifest with unreachable document", cwd=self.work)
        report = self.push_report()
        self.assertEqual(report["outcome"], "confirmed_success")
        self.assertEqual(report["durable_boundary"], "remote")
        self.assertTrue(report["claims"]["remote_checkpoint_durable"])
        self.assertFalse(report["claims"]["recovery_artifacts_reachable"])
        self.assertFalse(report["claims"]["remote_recovery"])
        self.assertIn("RECOVERY_ARTIFACTS_UNREACHABLE", report["blockers"])

    def test_untracked_manifest_cannot_be_pushed_as_recovery_state(self):
        manifest_path = self.work / "docs/devflow/tasks/4/manifest.json"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(
            self.valid_manifest_text(self.git("rev-parse", "HEAD", cwd=self.work)),
            encoding="utf-8",
        )
        report = self.push_report()
        self.assertEqual(report["outcome"], "confirmed_failure")
        self.assertEqual(report["error"]["code"], "MANIFEST_MISSING")
        self.assertEqual(report["durable_boundary"], "local")
        self.assertTrue(manifest_path.exists())

    def test_uncommitted_manifest_change_blocks_push(self):
        self.apply()
        manifest_path = self.work / "docs/devflow/tasks/4/manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["recovery"]["next"] = "uncommitted change"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        report = self.push_report()
        self.assertEqual(report["outcome"], "confirmed_failure")
        self.assertEqual(report["error"]["code"], "CONFLICT")

    def test_document_on_unpushed_side_branch_is_not_recoverable(self):
        self.git("checkout", "-b", "spec-only", cwd=self.work)
        (self.work / "docs/spec.md").write_text("spec\n", encoding="utf-8")
        spec_sha = self.commit("side spec")
        self.git("checkout", "devflow/4-task", cwd=self.work)
        report = self.apply(
            use_existing_head=True,
            selected_paths=[],
            documents={"spec": {"path": "docs/spec.md", "sha": spec_sha}},
        )
        self.assertEqual(report["error"]["code"], RECOVERY_ARTIFACTS_UNREACHABLE)
        self.assertFalse(report["claims"]["remote_recovery"])

    def test_first_owner_requires_explicit_authorization(self):
        report = self.apply(
            use_existing_head=True,
            selected_paths=[],
            authorized_owner_declaration=False,
        )
        self.assertEqual(report["outcome"], "confirmed_failure")
        self.assertEqual(report["error"]["code"], "CONFLICT")

    def test_first_owner_must_match_authenticated_actor(self):
        report = self.apply(
            use_existing_head=True,
            selected_paths=[],
            owner={"actor": "intruder", "claimed_at": "2026-12-14T00:00:00Z"},
        )
        self.assertEqual(report["error"]["code"], "CONFLICT")

    def test_first_owner_conflicts_with_existing_assignee(self):
        issue = {**ISSUE, "assignees": [{"login": "other"}]}
        with self.assertRaises(DevflowError) as caught:
            build_checkpoint_plan(
                repo=self.work,
                config=CONFIG,
                issue=issue,
                expected_identity=IDENTITY,
                remote="origin",
                selected_paths=[],
                expected_remote_head=self.git("ls-remote", "origin", "refs/heads/devflow/4-task").split()[0],
                base_sha=self.git("ls-remote", "origin", "refs/heads/main").split()[0],
                allow_empty_selected=True,
                actor="owner",
                allow_local_remote=True,
            )
        self.assertEqual(caught.exception.code, "CONFLICT")

    def test_ordinary_checkpoint_cannot_replace_existing_owner(self):
        self.apply()
        report = self.apply(
            use_existing_head=True,
            selected_paths=[],
            owner={"actor": "intruder", "claimed_at": "2026-12-14T00:00:00Z"},
        )
        self.assertEqual(report["error"]["code"], "CONFLICT")
        manifest = json.loads(
            (self.work / "docs/devflow/tasks/4/manifest.json").read_text(encoding="utf-8")
        )
        self.assertEqual(manifest["owner"]["actor"], "owner")

    def test_pending_handoff_allows_only_manifest_only_persistence(self):
        pending = self.pending_handoff()
        with self.assertRaises(DevflowError) as caught:
            self.apply(
                mode="local",
                selected_paths=["src/a.py"],
                actor="owner",
                agent="agent-b",
                session="session-b",
                handoff_authorized=True,
                handoff=pending["handoff"],
                expected_remote_head=self.git("ls-remote", "origin", "refs/heads/devflow/4-task").split()[0],
            )
        self.assertEqual(caught.exception.code, HANDOFF_PENDING)

    def test_handoff_local_persistence_is_distinct_from_remote_confirmation(self):
        pending = self.pending_handoff()
        local = self.apply(
            mode="manifest_only",
            selected_paths=[],
            actor="owner",
            agent="agent-b",
            session="session-b",
            handoff_authorized=True,
            handoff=pending["handoff"],
        )
        self.assertEqual(local["handoff"]["persistence"], "local_only")
        self.assertFalse(local["handoff"]["complete"])
        (self.work / "src/a.py").write_text("value = 3\n", encoding="utf-8")
        with self.assertRaises(DevflowError) as caught:
            self.apply(
                mode="local",
                selected_paths=["src/a.py"],
                actor="owner",
                agent="agent-b",
                session="session-b",
                handoff_authorized=True,
            )
        self.assertEqual(caught.exception.code, HANDOFF_PENDING, caught.exception.detail)
        expected = self.git("ls-remote", "origin", "refs/heads/devflow/4-task").split()[0]
        digest = self.plan(actor="owner", agent="agent-b", session="session-b")["outgoing"]["push"]["digest"]
        pushed = self.apply(
            mode="push",
            selected_paths=[],
            authorized_commit=False,
            authorized_push=True,
            expected_remote_head=expected,
            approved_outgoing_digest=digest,
            actor="owner",
            agent="agent-b",
            session="session-b",
        )
        self.assertEqual(pushed["durable_boundary"], "remote")
        self.assertEqual(pushed["handoff"]["persistence"], "remote_confirmed")
        self.assertTrue(pushed["handoff"]["complete"])
        confirmed_plan = self.plan(actor="owner", agent="agent-b", session="session-b")
        self.assertEqual(confirmed_plan["owner"]["handoff_remote_state"], "confirmed")
        for value in (4, 5):
            (self.work / "src/a.py").write_text("value = %d\n" % value, encoding="utf-8")
            follow_up = self.apply(
                mode="local",
                selected_paths=["src/a.py"],
                actor="owner",
                agent="agent-b",
                session="session-b",
            )
            self.assertEqual(follow_up["outcome"], "confirmed_success")

    def test_second_local_only_handoff_is_not_confirmed_by_first_remote_handoff(self):
        pending = self.pending_handoff()
        self.apply(
            mode="manifest_only",
            selected_paths=[],
            actor="owner",
            agent="agent-b",
            session="session-b",
            handoff_authorized=True,
            handoff=pending["handoff"],
        )
        expected = self.git("ls-remote", "origin", "refs/heads/devflow/4-task").split()[0]
        digest = self.plan(actor="owner", agent="agent-b", session="session-b")["outgoing"]["push"]["digest"]
        self.apply(
            mode="push",
            selected_paths=[],
            authorized_commit=False,
            authorized_push=True,
            expected_remote_head=expected,
            approved_outgoing_digest=digest,
            actor="owner",
            agent="agent-b",
            session="session-b",
        )
        manifest_path = self.work / "docs/devflow/tasks/4/manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        second_handoff = {
            "from_actor": "owner",
            "from_agent": "agent-b",
            "from_session": "session-b",
            "to_actor": "owner",
            "to_agent": "agent-c",
            "to_session": "session-c",
            "branch": "devflow/4-task",
            "checkpoint_sha": manifest["checkpoint"]["recorded_sha"],
            "state": "accept_pending_persistence",
            "requested_at": "2026-12-14T00:01:00Z",
        }
        manifest["handoff"] = second_handoff
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        self.git("add", "docs/devflow/tasks/4/manifest.json", cwd=self.work)
        self.git("commit", "-m", "second pending handoff", cwd=self.work)
        self.apply(
            mode="manifest_only",
            selected_paths=[],
            actor="owner",
            agent="agent-c",
            session="session-c",
            handoff_authorized=True,
            handoff=second_handoff,
        )
        (self.work / "src/a.py").write_text("value = 7\n", encoding="utf-8")
        with self.assertRaises(DevflowError) as caught:
            self.apply(
                mode="local",
                selected_paths=["src/a.py"],
                actor="owner",
                agent="agent-c",
                session="session-c",
            )
        self.assertEqual(caught.exception.code, HANDOFF_PENDING)
        expected = self.git("ls-remote", "origin", "refs/heads/devflow/4-task").split()[0]
        digest = self.plan(actor="owner", agent="agent-c", session="session-c")["outgoing"]["push"]["digest"]
        self.apply(
            mode="push",
            selected_paths=[],
            authorized_commit=False,
            authorized_push=True,
            expected_remote_head=expected,
            approved_outgoing_digest=digest,
            actor="owner",
            agent="agent-c",
            session="session-c",
        )
        follow_up = self.apply(
            mode="local",
            selected_paths=["src/a.py"],
            actor="owner",
            agent="agent-c",
            session="session-c",
        )
        self.assertEqual(follow_up["outcome"], "confirmed_success")

    def test_injected_handoff_record_is_refused(self):
        pending = self.pending_handoff()
        injected = dict(pending["handoff"])
        injected["to_agent"] = "agent-injected"
        report = self.apply(
            mode="manifest_only",
            selected_paths=[],
            actor="owner",
            agent="agent-b",
            session="session-b",
            handoff_authorized=True,
            handoff=injected,
        )
        self.assertEqual(report["error"]["code"], HANDOFF_CONFLICT)

    def test_custom_locator_must_use_canonical_path(self):
        report = self.apply(
            use_existing_head=True,
            selected_paths=[],
            manifest_path="docs/custom/manifest.json",
            manifest_locator_path="docs/other/manifest.path",
        )
        self.assertEqual(report["error"]["code"], "PATH_INVALID")

    def test_manifest_and_locator_cannot_be_the_same_file(self):
        report = self.apply(
            use_existing_head=True,
            selected_paths=[],
            manifest_path="docs/devflow/tasks/4/manifest.path",
            manifest_locator_path="docs/devflow/tasks/4/manifest.path",
        )
        self.assertEqual(report["error"]["code"], "PATH_INVALID")

    def test_untracked_custom_manifest_is_not_overwritten(self):
        self.apply()
        custom = self.work / "docs/custom/manifest.json"
        custom.parent.mkdir(parents=True, exist_ok=True)
        custom.write_text(
            (self.work / "docs/devflow/tasks/4/manifest.json").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        report = self.apply(
            use_existing_head=True,
            selected_paths=[],
            manifest_path="docs/custom/manifest.json",
        )
        self.assertEqual(report["error"]["code"], "CONFLICT")

    def test_custom_manifest_parent_symlink_is_refused(self):
        outside = self.root / "outside"
        outside.mkdir()
        link = self.work / "docs/link"
        link.symlink_to(outside, target_is_directory=True)
        with self.assertRaises(DevflowError) as caught:
            self.apply(
                use_existing_head=True,
                selected_paths=[],
                manifest_path="docs/link/manifest.json",
            )
        self.assertEqual(caught.exception.code, "PATH_INVALID")

    def test_default_manifest_conflicts_with_committed_custom_locator(self):
        locator = self.work / "docs/devflow/tasks/4/manifest.path"
        locator.parent.mkdir(parents=True, exist_ok=True)
        locator.write_text("docs/custom/manifest.json\n", encoding="utf-8")
        self.git("add", "docs/devflow/tasks/4/manifest.path", cwd=self.work)
        self.git("commit", "-m", "custom locator", cwd=self.work)
        report = self.apply(use_existing_head=True, selected_paths=[])
        self.assertEqual(report["error"]["code"], "CONFLICT")

    def test_push_follow_tags_does_not_send_tags(self):
        self.git("config", "push.followTags", "true", cwd=self.work)
        self.git("tag", "checkpoint-tag", cwd=self.work)
        sha = self.git("rev-parse", "HEAD", cwd=self.work)
        result = push_explicit(self.work, "origin", sha, "devflow/4-task")
        self.assertEqual(result["status"], "push_command_succeeded")
        self.assertEqual(self.git("ls-remote", "--tags", "origin", cwd=self.work), "")

    def test_mirror_remote_is_refused(self):
        self.git("config", "remote.origin.mirror", "true", cwd=self.work)
        sha = self.git("rev-parse", "HEAD", cwd=self.work)
        with self.assertRaises(DevflowError) as caught:
            push_explicit(self.work, "origin", sha, "devflow/4-task")
        self.assertEqual(caught.exception.code, GIT_SIDE_EFFECT)

    def test_multiple_push_urls_are_refused(self):
        second = self.root / "second.git"
        third = self.root / "third.git"
        self.git("init", "--bare", str(second), cwd=self.root)
        self.git("init", "--bare", str(third), cwd=self.root)
        self.git("remote", "set-url", "--push", "origin", str(second), cwd=self.work)
        self.git("remote", "set-url", "--add", "--push", "origin", str(third), cwd=self.work)
        sha = self.git("rev-parse", "HEAD", cwd=self.work)
        with self.assertRaises(DevflowError) as caught:
            push_explicit(self.work, "origin", sha, "devflow/4-task")
        self.assertEqual(caught.exception.code, GIT_SIDE_EFFECT)

    def test_actual_pushurl_is_used_for_the_same_repository(self):
        self.git("remote", "set-url", "--push", "origin", "file://" + str(self.bare), cwd=self.work)
        (self.work / "src/b.py").write_text("value = 2\n", encoding="utf-8")
        source = self.commit("pushurl source")
        result = push_explicit(self.work, "origin", source, "devflow/4-task")
        self.assertEqual(result["status"], "push_command_succeeded")
        self.assertEqual(
            self.git("ls-remote", str(self.bare), "refs/heads/devflow/4-task", cwd=self.work).split()[0],
            source,
        )

    def test_different_fetch_and_push_repositories_are_refused(self):
        second = self.root / "other-target.git"
        self.git("init", "--bare", str(second), cwd=self.root)
        self.git("commit", "--allow-empty", "-m", "other target head", cwd=self.work)
        self.git("push", str(second), "HEAD:refs/heads/devflow/4-task", cwd=self.work)
        self.git("remote", "set-url", "--push", "origin", str(second), cwd=self.work)
        expected = self.git("ls-remote", "origin", "refs/heads/devflow/4-task").split()[0]
        report = self.apply(
            mode="push",
            selected_paths=[],
            authorized_commit=False,
            authorized_push=True,
            expected_remote_head=expected,
            approved_outgoing_digest="0" * 64,
        )
        self.assertEqual(report["outcome"], "confirmed_failure")
        self.assertEqual(report["error"]["code"], "IDENTITY_MISMATCH")

    def test_same_repository_in_different_local_url_form_is_allowed(self):
        local = self.apply()
        self.git("remote", "set-url", "--push", "origin", "file://" + str(self.bare), cwd=self.work)
        report = self.push_report()
        self.assertEqual(report["outcome"], "confirmed_success")
        self.assertEqual(report["durable_boundary"], "remote")
        self.assertEqual(report["remote"]["actual_post_push_head"], local["manifest_commit"])

    def test_url_rewrite_configuration_is_refused(self):
        self.git("config", "url.example.insteadOf", "https://example.invalid/", cwd=self.work)
        sha = self.git("rev-parse", "HEAD", cwd=self.work)
        with self.assertRaises(DevflowError) as caught:
            push_explicit(self.work, "origin", sha, "devflow/4-task")
        self.assertEqual(caught.exception.code, GIT_SIDE_EFFECT)

    def test_commit_hook_policy_is_not_bypassed(self):
        hooks = self.work / ".git/hooks"
        hooks.mkdir(parents=True, exist_ok=True)
        hook = hooks / "pre-commit"
        hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        hook.chmod(0o755)
        with self.assertRaises(DevflowError) as caught:
            self.apply()
        self.assertEqual(caught.exception.code, GIT_SIDE_EFFECT)
        self.assertFalse((self.work / "docs/devflow/tasks/4/manifest.json").exists())

    def test_commit_signing_policy_is_not_bypassed(self):
        self.git("config", "commit.gpgSign", "true", cwd=self.work)
        with self.assertRaises(DevflowError) as caught:
            self.apply()
        self.assertEqual(caught.exception.code, GIT_SIDE_EFFECT)

    def test_pre_push_hook_policy_is_not_bypassed(self):
        hooks = self.work / ".git/hooks"
        hooks.mkdir(parents=True, exist_ok=True)
        hook = hooks / "pre-push"
        hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        hook.chmod(0o755)
        sha = self.git("rev-parse", "HEAD", cwd=self.work)
        with self.assertRaises(DevflowError) as caught:
            push_explicit(self.work, "origin", sha, "devflow/4-task")
        self.assertEqual(caught.exception.code, GIT_SIDE_EFFECT)


class DurableBoundaryTests(ApplyFixture):
    def test_push_exception_with_confirmed_target_preserves_remote_fact(self):
        local = self.apply()
        expected = self.git("ls-remote", "origin", "refs/heads/devflow/4-task").split()[0]
        digest = self.plan()["outgoing"]["push"]["digest"]
        real_push = apply_module.push_explicit

        def push_then_timeout(*args, **kwargs):
            real_push(*args, **kwargs)
            raise DevflowError(OFFLINE, "timed out after push")

        with patch("devflow.apply.push_explicit", side_effect=push_then_timeout):
            report = self.apply(
                mode="push",
                selected_paths=[],
                authorized_commit=False,
                authorized_push=True,
                expected_remote_head=expected,
                approved_outgoing_digest=digest,
            )
        self.assertEqual(report["outcome"], "unknown")
        self.assertEqual(report["durable_boundary"], "remote")
        self.assertTrue(report["remote"]["push"]["target_confirmed"])
        self.assertTrue(report["claims"]["remote_checkpoint_durable"])
        self.assertEqual(report["manifest_commit"], local["manifest_commit"])

    def test_staging_failure_preserves_no_commit_claim(self):
        with patch("devflow.apply.stage_literals", side_effect=DevflowError("STAGE_FAILED", "failed")):
            report = self.apply()
        self.assertEqual(report["outcome"], "confirmed_failure")
        self.assertEqual(report["error"]["code"], "STAGE_FAILED")
        self.assertIsNone(report["manifest_commit"])
        self.assertFalse(report["writes"]["commit"])

    def test_commit_scope_failure_preserves_actual_code_commit(self):
        with patch("devflow.apply.verify_commit_scope", side_effect=DevflowError("SCOPE_FAILED", "failed")):
            report = self.apply()
        self.assertEqual(report["outcome"], "partial_success")
        self.assertEqual(report["durable_boundary"], "code_only")
        self.assertEqual(report["checkpoint_sha"], self.git("rev-parse", "HEAD", cwd=self.work))
        self.assertIsNone(report["manifest_commit"])

    def test_manifest_scope_failure_preserves_actual_manifest_commit(self):
        self.apply()
        with patch("devflow.apply.verify_commit_scope", side_effect=DevflowError("SCOPE_FAILED", "failed")):
            report = self.apply(
                mode="manifest_only",
                selected_paths=[],
                recovery={**RECOVERY, "next": "scope verification fixture"},
            )
        self.assertEqual(report["outcome"], "partial_success")
        self.assertIsNotNone(report["manifest_commit"], report["error"])
        self.assertEqual(report["durable_boundary"], "local")

    def test_push_reports_recorded_checkpoint_manifest_and_source_separately(self):
        local = self.apply()
        report = self.push_report()
        manifest = json.loads(
            (self.work / "docs/devflow/tasks/4/manifest.json").read_text(encoding="utf-8")
        )
        self.assertEqual(report["checkpoint_sha"], manifest["checkpoint"]["recorded_sha"])
        self.assertEqual(report["checkpoint_sha"], local["checkpoint_sha"])
        self.assertEqual(report["manifest_commit"], local["manifest_commit"])
        self.assertEqual(report["push_source"], local["manifest_commit"])
        self.assertEqual(report["remote"]["actual_post_push_head"], local["manifest_commit"])
        self.assertNotEqual(report["checkpoint_sha"], report["manifest_commit"])

    def test_push_timeout_is_unknown_with_local_boundary(self):
        local = self.apply()
        expected = self.git("ls-remote", "origin", "refs/heads/devflow/4-task").split()[0]
        digest = self.plan()["outgoing"]["push"]["digest"]
        with patch("devflow.apply.push_explicit", side_effect=DevflowError(OFFLINE, "timed out")):
            report = self.apply(
                mode="push",
                selected_paths=[],
                authorized_commit=False,
                authorized_push=True,
                expected_remote_head=expected,
                approved_outgoing_digest=digest,
            )
        self.assertEqual(report["outcome"], "unknown")
        self.assertEqual(report["durable_boundary"], "local")
        self.assertEqual(report["push_source"], local["manifest_commit"])
        self.assertEqual(report["manifest_commit"], local["manifest_commit"])

    def test_post_push_read_failure_is_unknown_and_preserves_push_result(self):
        local = self.apply()
        expected = self.git("ls-remote", "origin", "refs/heads/devflow/4-task").split()[0]
        digest = self.plan()["outgoing"]["push"]["digest"]
        flag = {"pushed": False}
        real_push = apply_module.push_explicit
        real_remote = apply_module.remote_head

        def fake_push(*args, **kwargs):
            result = real_push(*args, **kwargs)
            flag["pushed"] = True
            return result

        def fake_remote(*args, **kwargs):
            if flag["pushed"]:
                raise DevflowError(REMOTE_OBJECTS_UNREADABLE, "post-read failed")
            return real_remote(*args, **kwargs)

        with patch.object(apply_module, "push_explicit", side_effect=fake_push), patch.object(
            apply_module, "remote_head", side_effect=fake_remote
        ):
            report = self.apply(
                mode="push",
                selected_paths=[],
                authorized_commit=False,
                authorized_push=True,
                expected_remote_head=expected,
                approved_outgoing_digest=digest,
            )
        self.assertEqual(report["outcome"], "unknown")
        self.assertEqual(report["remote"]["push"]["status"], "push_command_succeeded")
        self.assertIsNone(report["remote"]["actual_post_push_head"])
        self.assertEqual(report["manifest_commit"], local["manifest_commit"])


if __name__ == "__main__":
    unittest.main()
