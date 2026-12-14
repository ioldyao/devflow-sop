from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from devflow.errors import DevflowError, EVIDENCE_UNRECOVERABLE, IDENTITY_MISMATCH, MANIFEST_PATH_UNKNOWN
from devflow.resume import build_resume_report

REPOSITORY = {"id": "R_test", "node_id": "R_test", "full_name": "owner/repo"}
ISSUE = {
    "number": 4,
    "node_id": "I_test",
    "lifecycle": {"state": "In progress"},
    "assignees": [{"login": "owner"}],
    "updated_at": "2026-12-14T00:00:00Z",
}


class ResumeTests(unittest.TestCase):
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

    def git(self, *args: str, cwd: Path | None = None) -> str:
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

    def commit(self, message: str) -> str:
        self.git("add", "--all", cwd=self.work)
        self.git("commit", "-m", message, cwd=self.work)
        return self.git("rev-parse", "HEAD", cwd=self.work)

    def write_manifest(
        self,
        checkpoint_sha: str,
        *,
        issue_number: int = 4,
        document_path: str = "docs/design.md",
        recovery: dict | None = None,
        documents: dict | None = None,
    ) -> str:
        manifest = {
            "schema": "devflow.task-manifest/v1",
            "task": {
                "repository_id": "R_test",
                "repository_full_name": "owner/repo",
                "issue_number": issue_number,
                "issue_node_id": "I_test",
            },
            "owner": {"actor": "owner", "claimed_at": "2026-12-14T00:00:00Z"},
            "checkpoint": {
                "branch": "devflow/4-task",
                "base": "main",
                "recorded_sha": checkpoint_sha,
                "verified_at": "2026-12-14T00:00:00Z",
            },
            "documents": documents if documents is not None else {
                "design": {
                    "path": document_path,
                    "sha": checkpoint_sha,
                }
            },
            "verification": {
                "sha": checkpoint_sha,
                "status": "passed",
                "recorded_at": "2026-12-14T00:00:00Z",
            },
            "recovery": recovery if recovery is not None else {
                "completed": ["checkpoint"],
                "remaining": ["review"],
                "blockers": [],
                "next": "run review",
            },
        }
        path = self.work / "docs/devflow/tasks/4/manifest.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        return self.commit("add manifest")

    def make_history(self) -> tuple[str, str]:
        (self.work / "docs").mkdir(exist_ok=True)
        (self.work / "docs/design.md").write_text("design\n", encoding="utf-8")
        checkpoint_sha = self.commit("checkpoint")
        manifest_commit = self.write_manifest(checkpoint_sha)
        self.git("push", "-u", "origin", "devflow/4-task", cwd=self.work)
        return checkpoint_sha, manifest_commit

    def resume(self, **overrides):
        arguments = {
            "repo": self.work,
            "repository": REPOSITORY,
            "issue": {**ISSUE, "snapshot": {
                "completed": ["checkpoint"],
                "remaining": ["review"],
                "blockers": [],
                "next": "run review",
            }},
            "remote": "origin",
            "branch_pattern": "devflow/<issue-number>-<slug>",
            "docs_root": "docs/devflow/tasks",
            "current_actor": "owner",
            "allow_local_remote": True,
            "integration_branch": "main",
        }
        arguments.update(overrides)
        return build_resume_report(**arguments)

    def test_resume_without_fetch_reports_unconfirmed_remote_evidence(self):
        checkpoint_sha, manifest_commit = self.make_history()
        report = self.resume()
        self.assertEqual(report["remote"]["head"], manifest_commit)
        self.assertEqual(report["manifest"]["head_state"], "HEAD_MATCH")
        self.assertTrue(report["documents"]["design"]["remote_ref_contains"])
        self.assertFalse(report["documents"]["design"]["remote_recoverable_confirmed"])
        self.assertFalse(report["claims"]["remote_recovery"])
        self.assertIn("EVIDENCE_UNRECOVERABLE", report["blockers"])
        self.assertEqual(report["writes"], {"checkout": False, "commit": False, "push": False, "tracker": False, "claim": False})

    def test_local_ref_claim_does_not_prove_remote_recoverability(self):
        _checkpoint_sha, _manifest_commit = self.make_history()
        remote_head = self.git("rev-parse", "devflow/4-task", cwd=self.work)
        self.git(
            "fetch",
            str(self.bare),
            "devflow/4-task:refs/devflow/fetch/issue-4",
            cwd=self.work,
        )
        report = self.resume(
            fetched_refs=[{"ref": "refs/devflow/fetch/issue-4", "sha": remote_head}]
        )
        self.assertTrue(report["documents"]["design"]["remote_ref_contains"])
        self.assertFalse(report["documents"]["design"]["remote_recoverable_confirmed"])
        self.assertFalse(report["claims"]["remote_recovery"])

    def test_authorized_controlled_fetch_and_independent_clone_confirm_recovery(self):
        checkpoint_sha, _manifest_commit = self.make_history()
        report = self.resume(
            fetch_authorized=True,
            fetch_ref="refs/devflow/fetch/issue-4",
        )
        self.assertTrue(report["documents"]["design"]["remote_recoverable_confirmed"])
        self.assertTrue(report["claims"]["remote_recovery"])
        self.assertNotIn("EVIDENCE_UNRECOVERABLE", report["blockers"])
        self.assertEqual(report["remote"]["fetch"]["method"], "controlled_fetch")

        clone = self.root / "independent-clone"
        self.git("clone", "--quiet", str(self.bare), str(clone), cwd=self.root)
        self.assertEqual(
            self.git("cat-file", "-t", f"{checkpoint_sha}:docs/design.md", cwd=clone),
            "blob",
        )

    def test_persisted_recovery_blocker_prevents_implementation_recommendation(self):
        (self.work / "docs").mkdir(exist_ok=True)
        (self.work / "docs/design.md").write_text("design\n", encoding="utf-8")
        checkpoint_sha = self.commit("checkpoint")
        recovery = {
            "completed": ["checkpoint"],
            "remaining": ["review"],
            "blockers": ["review has not approved implementation"],
            "next": "wait for reviewer approval",
        }
        self.write_manifest(checkpoint_sha, recovery=recovery)
        self.git("push", "-u", "origin", "devflow/4-task", cwd=self.work)
        report = self.resume(
            issue={**ISSUE, "snapshot": recovery},
            fetch_authorized=True,
            fetch_ref="refs/devflow/fetch/issue-4",
        )
        self.assertIn("RECOVERY_BLOCKED", report["blockers"])
        self.assertFalse(report["eligible_for_implementation"])
        self.assertNotEqual(report["recommended_stage"], "devflow-implement")
        self.assertTrue(report["claims"]["remote_recovery"])

    def test_document_on_unpushed_side_branch_is_not_remote_recoverable(self):
        self.git("checkout", "-b", "spec-only", cwd=self.work)
        (self.work / "docs").mkdir(exist_ok=True)
        (self.work / "docs/spec.md").write_text("spec\n", encoding="utf-8")
        spec_sha = self.commit("side spec")
        self.git("checkout", "devflow/4-task", cwd=self.work)
        (self.work / "docs").mkdir(exist_ok=True)
        (self.work / "docs/design.md").write_text("design\n", encoding="utf-8")
        checkpoint_sha = self.commit("checkpoint")
        self.write_manifest(
            checkpoint_sha,
            documents={"spec": {"path": "docs/spec.md", "sha": spec_sha}},
        )
        self.git("push", "-u", "origin", "devflow/4-task", cwd=self.work)
        report = self.resume(
            fetch_authorized=True,
            fetch_ref="refs/devflow/fetch/issue-4-spec",
        )
        self.assertEqual(report["documents"]["spec"]["object_local"], True)
        self.assertFalse(report["documents"]["spec"]["remote_ref_contains"])
        self.assertEqual(report["documents"]["spec"]["state"], EVIDENCE_UNRECOVERABLE)
        self.assertFalse(report["claims"]["remote_recovery"])
        self.assertIn(EVIDENCE_UNRECOVERABLE, report["blockers"])

    def test_historical_manifest_is_reported_as_context_only(self):
        _checkpoint_sha, manifest_commit = self.make_history()
        (self.work / "later.txt").write_text("later\n", encoding="utf-8")
        later = self.commit("later work")
        self.git("push", cwd=self.work)
        report = self.resume()
        self.assertEqual(report["remote"]["head"], later)
        self.assertEqual(report["manifest"]["manifest_commit"], manifest_commit)
        self.assertTrue(report["manifest"]["historical"])
        self.assertIn("MANIFEST_HISTORICAL", report["blockers"])
        self.assertIn("HEAD_MOVED", report["manifest"]["head_state"])

    def test_identity_mismatch_stops(self):
        checkpoint_sha, _manifest_commit = self.make_history()
        self.write_manifest(checkpoint_sha, issue_number=5)
        self.git("push", cwd=self.work)
        with self.assertRaises(DevflowError) as caught:
            self.resume()
        self.assertEqual(caught.exception.code, IDENTITY_MISMATCH)

    def test_missing_manifest_is_partial_report_without_claims(self):
        (self.work / "docs").mkdir()
        (self.work / "docs/design.md").write_text("design\n", encoding="utf-8")
        self.commit("checkpoint only")
        self.git("push", "-u", "origin", "devflow/4-task", cwd=self.work)
        report = self.resume()
        self.assertEqual(report["manifest"]["path"], None)
        self.assertFalse(report["manifest"]["report"].get("present", False))
        self.assertIn(MANIFEST_PATH_UNKNOWN, report["blockers"])
        self.assertFalse(report["claims"]["remote_recovery"])

    def test_custom_manifest_locator_is_used(self):
        self.make_history()
        custom = self.work / "docs/custom/task-manifest.json"
        custom.parent.mkdir(parents=True)
        self.git("mv", "docs/devflow/tasks/4/manifest.json", str(custom), cwd=self.work)
        locator = self.work / "docs/devflow/tasks/4/manifest.path"
        locator.write_text("docs/custom/task-manifest.json\n", encoding="utf-8")
        self.commit("move manifest and add locator")
        self.git("push", cwd=self.work)
        report = self.resume()
        self.assertEqual(report["manifest"]["path"], "docs/custom/task-manifest.json")
        self.assertEqual(report["manifest"]["source"], "locator")

    def test_malformed_locator_fails_closed(self):
        (self.work / "docs/devflow/tasks/4").mkdir(parents=True)
        (self.work / "docs/devflow/tasks/4/manifest.path").write_text("../escape.json\n", encoding="utf-8")
        self.commit("malformed locator")
        self.git("push", "-u", "origin", "devflow/4-task", cwd=self.work)
        with self.assertRaises(DevflowError) as caught:
            self.resume()
        self.assertIn(caught.exception.code, {MANIFEST_PATH_UNKNOWN, "PATH_INVALID"})

    def test_dirty_worktree_is_local_only(self):
        self.make_history()
        (self.work / "dirty.txt").write_text("dirty\n", encoding="utf-8")
        report = self.resume()
        self.assertTrue(report["local"]["local_only"])
        self.assertIn("LOCAL_ONLY", report["blockers"])

    def test_local_remote_is_refused_without_test_isolation(self):
        self.make_history()
        with self.assertRaises(DevflowError) as caught:
            self.resume(allow_local_remote=False)
        self.assertEqual(caught.exception.code, "IDENTITY_MISMATCH")

    def test_fresh_clone_on_main_is_not_local_only(self):
        self.make_history()
        clone = self.root / "fresh-clone"
        self.git("clone", "--quiet", "--branch", "main", str(self.bare), str(clone), cwd=self.root)
        report = self.resume(repo=clone)
        self.assertEqual(report["local"]["current_branch"], "main")
        self.assertEqual(report["local"]["state"], "different_branch")
        self.assertFalse(report["local"]["local_only"])
        self.assertNotIn("LOCAL_ONLY", report["blockers"])
        self.assertEqual(report["remote"]["identity"]["kind"], "local")

    def test_recommendation_does_not_continue_when_evidence_is_unconfirmed(self):
        self.make_history()
        report = self.resume()
        self.assertFalse(report["eligible_for_implementation"])
        self.assertNotEqual(report["recommended_stage"], "devflow-implement")
        self.assertIn("EVIDENCE_UNRECOVERABLE", report["blockers"])
        self.assertEqual(report["live_facts"]["pull_requests"], "not_collected")
        self.assertEqual(report["live_facts"]["checks"], "not_collected")

    def test_historical_manifest_fallback_after_tip_deletion(self):
        _checkpoint_sha, manifest_commit = self.make_history()
        (self.work / "docs/devflow/tasks/4/manifest.json").unlink()
        self.commit("delete manifest at tip")
        self.git("push", cwd=self.work)
        report = self.resume()
        self.assertTrue(report["manifest"]["historical"])
        self.assertEqual(report["manifest"]["manifest_commit"], manifest_commit)
        self.assertIn("MANIFEST_HISTORICAL", report["blockers"])

    def test_symlink_document_is_not_a_recoverable_document_file(self):
        (self.work / "docs").mkdir()
        (self.work / "docs/design.md").write_text("design\n", encoding="utf-8")
        checkpoint_sha = self.commit("checkpoint")
        (self.work / "docs/link.md").symlink_to("design.md")
        symlink_commit = self.commit("symlink")
        self.write_manifest(symlink_commit, document_path="docs/link.md")
        self.git("push", "-u", "origin", "devflow/4-task", cwd=self.work)
        report = self.resume()
        evidence = report["documents"]["design"]
        self.assertTrue(evidence["is_symlink"])
        self.assertFalse(evidence["path_resolves_at_sha"])
        self.assertEqual(evidence["state"], "EVIDENCE_MISSING")
        self.assertIn("EVIDENCE_MISSING", report["blockers"])
        self.assertNotEqual(checkpoint_sha, symlink_commit)


if __name__ == "__main__":
    unittest.main()
