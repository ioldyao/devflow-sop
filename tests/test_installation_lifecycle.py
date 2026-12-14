"""Isolated filesystem lifecycle tests for Issue #5 installation."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from devflow.distribution import build_distribution, verify_distribution
from devflow.errors import DevflowError
from devflow.installation_apply import (
    _new_journal,
    _write_journal,
    apply_install,
    apply_uninstall,
    apply_upgrade,
    recover_journal,
)
from devflow.installation_doctor import doctor_local
from devflow.installation_fs import create_no_clobber, hash_file, replace_verified, unlink_verified
from devflow.installation_init import init_template
from devflow.installation_manifest import manifest_bytes, verify_installed_files
from devflow.installation_plan import plan_install, plan_uninstall, plan_upgrade
from tests.installation_fixtures import make_git_source


ROOT = Path(__file__).resolve().parents[1]


class LifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = Path(tempfile.mkdtemp(prefix="devflow-lifecycle-test-"))
        source_a, cls.commit_a = make_git_source(cls.temp, "source-a")
        cls.dist_a = cls.temp / "dist-a"
        build_distribution(source_a, cls.dist_a, "0.0.1-test", cls.commit_a)

        def mutate(source: Path) -> None:
            (source / "skills" / "devflow-status" / "SKILL.md").write_text(
                (source / "skills" / "devflow-status" / "SKILL.md").read_text(encoding="utf-8") + "\n<!-- v2 -->\n",
                encoding="utf-8",
            )
            (source / "skills" / "devflow-review" / "references" / "finding-dispositions.md").unlink()

        source_b, cls.commit_b = make_git_source(cls.temp, "source-b", mutate)
        cls.dist_b = cls.temp / "dist-b"
        build_distribution(source_b, cls.dist_b, "0.0.2-test", cls.commit_b)

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.temp, ignore_errors=True)

    def project(self, name: str) -> Path:
        path = self.temp / name
        path.mkdir(parents=True)
        return path

    def dist(self, name: str) -> dict:
        path = self.dist_a if name == "a" else self.dist_b
        return verify_distribution(path)

    def test_install_launcher_doctor_and_no_pycache(self) -> None:
        project = self.project("install")
        distribution = self.dist("a")
        plan = plan_install(project, distribution, None)
        self.assertEqual(plan["conflicts"], [])
        result = apply_install(project, distribution["root"], distribution)
        self.assertEqual(result["outcome"], "confirmed_success")
        manifest = json.loads((project / ".devflow" / "installation.json").read_text(encoding="utf-8"))
        self.assertTrue(all(record["state"] == "verified" for record in verify_installed_files(project, manifest)))
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        run = subprocess.run(
            [sys.executable, str(project / ".devflow" / "bin" / "devflow.py"), "doctor", "--project-root", str(project), "--json"],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        report = json.loads(run.stdout)
        self.assertEqual(report["local_consistency"], "valid")
        self.assertEqual(list(project.rglob("__pycache__")), [])

    def test_launcher_from_subdirectory(self) -> None:
        project = self.project("subdir")
        distribution = self.dist("a")
        apply_install(project, distribution["root"], distribution)
        nested = project / "nested" / "deeper"
        nested.mkdir(parents=True)
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        run = subprocess.run(
            [sys.executable, "../../.devflow/bin/devflow.py", "doctor", "--json"],
            cwd=nested,
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout)["project_root"], str(project.resolve()))

    def test_unowned_identical_bytes_are_not_adopted(self) -> None:
        project = self.project("unowned-identical")
        distribution = self.dist("a")
        target = project / ".claude" / "skills" / "devflow-status" / "SKILL.md"
        target.parent.mkdir(parents=True)
        shutil.copyfile(self.dist_a / ".claude" / "skills" / "devflow-status" / "SKILL.md", target)
        before = target.read_bytes()
        plan = plan_install(project, distribution, None)
        self.assertTrue(plan["conflicts"])
        result = apply_install(project, distribution["root"], distribution)
        self.assertEqual(result["outcome"], "confirmed_failure")
        self.assertEqual(target.read_bytes(), before)
        self.assertFalse((project / ".devflow" / "installation.json").exists())

    def test_no_clobber_when_target_appears(self) -> None:
        project = self.project("no-clobber")
        source = self.dist_a / ".devflow" / "LICENSE"
        target = project / ".devflow" / "LICENSE"
        target.parent.mkdir(parents=True)
        target.write_text("user file", encoding="utf-8")
        with self.assertRaises(DevflowError):
            create_no_clobber(project, ".devflow/LICENSE", source)
        self.assertEqual(target.read_text(encoding="utf-8"), "user file")

    def test_symlink_destination_refused(self) -> None:
        project = self.project("symlink")
        distribution = self.dist("a")
        outside = self.temp / "outside-skill.md"
        outside.write_text("outside", encoding="utf-8")
        target = project / ".claude" / "skills" / "devflow-status" / "SKILL.md"
        target.parent.mkdir(parents=True)
        target.symlink_to(outside)
        result = apply_install(project, distribution["root"], distribution)
        self.assertEqual(result["outcome"], "confirmed_failure")
        self.assertEqual(outside.read_text(encoding="utf-8"), "outside")

    def test_upgrade_replaces_and_deletes_obsolete(self) -> None:
        project = self.project("upgrade")
        a = self.dist("a")
        b = self.dist("b")
        self.assertEqual(apply_install(project, a["root"], a)["outcome"], "confirmed_success")
        plan = plan_upgrade(project, json.loads((project / ".devflow" / "installation.json").read_text()), a["inventory"], b)
        self.assertEqual(plan["conflicts"], [])
        result = apply_upgrade(
            project,
            json.loads((project / ".devflow" / "installation.json").read_text()),
            a["inventory"],
            b["root"],
            b,
        )
        self.assertEqual(result["outcome"], "confirmed_success")
        self.assertIn("<!-- v2 -->", (project / ".claude" / "skills" / "devflow-status" / "SKILL.md").read_text())
        self.assertFalse((project / ".claude" / "skills" / "devflow-review" / "references" / "finding-dispositions.md").exists())
        self.assertEqual(doctor_local(project)["local_consistency"], "valid")

    def test_uninstall_completes_when_distribution_metadata_is_already_absent(self) -> None:
        project = self.project("uninstall-metadata-absent")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        manifest = json.loads((project / ".devflow" / "installation.json").read_text())
        (project / ".devflow" / "distribution.json").unlink()
        result = apply_uninstall(project, manifest, a["inventory"])
        self.assertEqual(result["outcome"], "confirmed_success")
        self.assertFalse((project / ".devflow" / "installation.json").exists())
        self.assertFalse((project / ".devflow" / "installation.pending.json").exists())

    def test_uninstall_with_no_deletable_files_does_not_write_invalid_journal(self) -> None:
        project = self.project("uninstall-no-deletable")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        manifest = json.loads((project / ".devflow" / "installation.json").read_text())
        for record in manifest["files"]:
            if record["role"] == "distribution_metadata":
                continue
            path = project / record["path"]
            path.write_bytes(path.read_bytes() + b"\nuser edit\n")
        result = apply_uninstall(project, manifest, a["inventory"])
        self.assertEqual(result["outcome"], "partial_success")
        self.assertFalse((project / ".devflow" / "installation.pending.json").exists())
        self.assertTrue((project / ".devflow" / "installation.json").exists())
        self.assertEqual(doctor_local(project)["journal"]["state"], "clean")

    def test_uninstall_preserves_modified_file_and_manifest(self) -> None:
        project = self.project("uninstall-preserve")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        target = project / ".claude" / "skills" / "devflow-task" / "SKILL.md"
        target.write_text(target.read_text(encoding="utf-8") + "\nuser edit\n", encoding="utf-8")
        result = apply_uninstall(
            project,
            json.loads((project / ".devflow" / "installation.json").read_text()),
            a["inventory"],
        )
        self.assertEqual(result["outcome"], "partial_success")
        self.assertTrue(target.exists())
        self.assertTrue((project / ".devflow" / "installation.json").exists())

    def test_full_uninstall_removes_only_owned_payload(self) -> None:
        project = self.project("uninstall-clean")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        config = project / ".devflow" / "config.json"
        config.write_text("{}\n", encoding="utf-8")
        unlisted = project / ".devflow" / "notes" / "user.txt"
        unlisted.parent.mkdir()
        unlisted.write_text("keep\n", encoding="utf-8")
        result = apply_uninstall(
            project,
            json.loads((project / ".devflow" / "installation.json").read_text()),
            a["inventory"],
        )
        self.assertEqual(result["outcome"], "confirmed_success")
        self.assertTrue(config.exists())
        self.assertTrue(unlisted.exists())
        self.assertFalse((project / ".devflow" / "installation.json").exists())
        self.assertFalse((project / ".devflow" / "distribution.json").exists())
        self.assertFalse((project / ".claude" / "skills" / "devflow-status" / "SKILL.md").exists())
        self.assertTrue((project / ".claude" / "skills" / "devflow-status").is_dir())

    def test_invalid_journal_blocks_and_is_reported(self) -> None:
        project = self.project("invalid-journal")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        (project / ".devflow" / "installation.pending.json").write_text("{not json", encoding="utf-8")
        report = recover_journal(project)
        self.assertEqual(report["state"], "invalid_journal")
        result = apply_install(project, a["root"], a)
        self.assertEqual(result["outcome"], "confirmed_failure")
        self.assertEqual(result["error"]["code"], "INSTALL_JOURNAL_INVALID")

    def test_journal_ambiguous_is_not_ownership(self) -> None:
        project = self.project("journal")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        target = project / ".claude" / "skills" / "devflow-status" / "SKILL.md"
        journal = {
            "schema": "devflow.installation-journal/v1",
            "operation_id": "test",
            "operation": "install",
            "started_at": "2026-12-14T00:00:00Z",
            "previous_manifest_sha256": None,
            "target": {"version": "0.0.1-test", "source_commit": self.commit_a, "distribution_sha256": a["distribution_sha256"]},
            "paths": [
                {
                    "path": ".claude/skills/devflow-status/SKILL.md",
                    "role": "portable_skill",
                    "action": "create",
                    "pre_state": "absent",
                    "expected_sha256": a["files"][0]["sha256"],
                    "planned_at": "2026-12-14T00:00:00Z",
                    "attempt_started_at": "2026-12-14T00:00:01Z",
                    "completed_at": None,
                    "observed_after": None,
                    "status": "attempted",
                }
            ],
        }
        _write_journal(project, journal, create=True)
        report = recover_journal(project)
        self.assertEqual(report["paths"][0]["observed_state"], "unknown")
        self.assertTrue(target.exists())

    def test_template_init_does_not_create_config(self) -> None:
        project = self.project("template")
        report = init_template(project, apply=True)
        self.assertFalse(report["initialized"])
        self.assertTrue((project / ".devflow" / "config.template.json").exists())
        self.assertFalse((project / ".devflow" / "config.json").exists())

    def test_existing_config_is_never_overwritten(self) -> None:
        project = self.project("existing-config")
        config = project / ".devflow" / "config.template.json"
        config.parent.mkdir(parents=True)
        config.write_text("user config", encoding="utf-8")
        with self.assertRaises(DevflowError):
            init_template(project, apply=True)
        self.assertEqual(config.read_text(encoding="utf-8"), "user config")

    def test_dry_run_performs_no_writes(self) -> None:
        project = self.project("dry-run")
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        run = subprocess.run(
            [
                sys.executable,
                "-m",
                "devflow",
                "install",
                "--project-root",
                str(project),
                "--source",
                str(self.dist_a),
                "--version",
                "0.0.1-test",
                "--source-commit",
                self.commit_a,
                "--json",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        report = json.loads(run.stdout)
        self.assertEqual(report["outcome"], "dry_run")
        self.assertFalse(report["writes_performed"])
        self.assertEqual(list(project.iterdir()), [])

    def test_explicit_other_project_root(self) -> None:
        project = self.project("explicit-root")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        other = self.temp / "other-cwd"
        other.mkdir()
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        run = subprocess.run(
            [
                sys.executable,
                str(project / ".devflow" / "bin" / "devflow.py"),
                "doctor",
                "--project-root",
                str(project),
                "--json",
            ],
            cwd=other,
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout)["project_root"], str(project.resolve()))

    def test_hardlink_destination_refused(self) -> None:
        project = self.project("hardlink")
        distribution = self.dist("a")
        target = project / ".devflow" / "LICENSE"
        target.parent.mkdir(parents=True)
        other = project / "other.txt"
        other.write_text("same inode", encoding="utf-8")
        os.link(other, target)
        result = apply_install(project, distribution["root"], distribution)
        self.assertEqual(result["outcome"], "confirmed_failure")
        self.assertEqual(other.read_text(encoding="utf-8"), "same inode")

    def test_fresh_clone_vendored_copy(self) -> None:
        project = self.project("vendored")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        clone = self.temp / "clone"
        shutil.copytree(project, clone)
        report = doctor_local(clone)
        self.assertEqual(report["local_consistency"], "valid")
        self.assertEqual(report["skills"]["links"]["state"], "valid")

    def test_fresh_git_clone_of_vendored_project(self) -> None:
        project = self.project("git-vendored")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        git = ["git", "-c", "user.name=test", "-c", "user.email=test@example.invalid"]
        subprocess.run(["git", "init", "-q"], cwd=project, check=True)
        subprocess.run(git + ["add", "."], cwd=project, check=True)
        subprocess.run(git + ["commit", "-qm", "vendored install"], cwd=project, check=True)
        clone = self.temp / "git-clone"
        subprocess.run(["git", "clone", "-q", str(project), str(clone)], check=True)
        report = doctor_local(clone)
        self.assertEqual(report["local_consistency"], "valid")
        self.assertEqual(report["manifest"]["kit"]["version"], "0.0.1-test")

    def test_user_files_are_untouched(self) -> None:
        project = self.project("user-files")
        files = {
            "AGENTS.md": "agents\n",
            "CLAUDE.md": "claude\n",
            ".devflow/config.json": "{}\n",
            "docs/devflow/tasks/1/manifest.json": "{}\n",
            ".claude/skills/custom/SKILL.md": "custom\n",
        }
        for relative, text in files.items():
            path = project / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        distribution = self.dist("a")
        apply_install(project, distribution["root"], distribution)
        for relative, text in files.items():
            self.assertEqual((project / relative).read_text(encoding="utf-8"), text, relative)

    def test_doctor_reports_independent_baseline(self) -> None:
        project = self.project("doctor-baseline")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        external = doctor_local(project, baseline_path=self.dist_a / ".devflow" / "distribution.json")
        self.assertEqual(external["independent_baseline"], "verified")
        self.assertEqual(external["baseline_scope"], "independent")
        local = doctor_local(project, baseline_path=project / ".devflow" / "distribution.json")
        self.assertEqual(local["independent_baseline"], "unverified")
        self.assertEqual(local["baseline_scope"], "project_local")

    def test_doctor_rejects_manifest_omitting_inventory_files(self) -> None:
        project = self.project("doctor-truncated-manifest")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        manifest_path = project / ".devflow" / "installation.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["files"] = [record for record in manifest["files"] if record["path"] == ".devflow/LICENSE"]
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        report = doctor_local(project)
        self.assertEqual(report["local_consistency"], "invalid")

    def test_doctor_symlinked_devflow_reports_invalid(self) -> None:
        project = self.project("doctor-symlink")
        outside = self.temp / "doctor-symlink-outside"
        outside.mkdir()
        (project / ".devflow").symlink_to(outside, target_is_directory=True)
        report = doctor_local(project)
        self.assertEqual(report["local_consistency"], "invalid")
        self.assertIn("manifest", report)

    def test_doctor_reports_journal_when_manifest_missing(self) -> None:
        project = self.project("doctor-journal-only")
        a = self.dist("a")
        target = project / ".claude" / "skills" / "devflow-status" / "SKILL.md"
        target.parent.mkdir(parents=True)
        target.write_bytes((self.dist_a / ".claude" / "skills" / "devflow-status" / "SKILL.md").read_bytes())
        journal = {
            "schema": "devflow.installation-journal/v1",
            "operation_id": "doctor-test",
            "operation": "install",
            "started_at": "2026-12-14T00:00:00Z",
            "previous_manifest_sha256": None,
            "target": {"version": a["version"], "source_commit": a["source_commit"], "distribution_sha256": a["distribution_sha256"]},
            "paths": [
                {
                    "path": ".claude/skills/devflow-status/SKILL.md",
                    "role": "portable_skill",
                    "action": "create",
                    "pre_state": "absent",
                    "expected_sha256": next(r["sha256"] for r in a["files"] if r["path"] == ".claude/skills/devflow-status/SKILL.md"),
                    "planned_at": "2026-12-14T00:00:00Z",
                    "attempt_started_at": None,
                    "completed_at": None,
                    "observed_after": None,
                    "status": "planned",
                }
            ],
        }
        _write_journal(project, journal, create=True)
        report = doctor_local(project)
        self.assertEqual(report["local_consistency"], "operation_incomplete")
        self.assertEqual(report["journal"]["state"], "operation_incomplete")

    def test_malicious_journal_path_is_rejected(self) -> None:
        project = self.project("journal-path")
        (project / ".devflow").mkdir()
        journal = {
            "schema": "devflow.installation-journal/v1",
            "operation_id": "bad",
            "operation": "install",
            "started_at": "2026-12-14T00:00:00Z",
            "previous_manifest_sha256": None,
            "target": {"version": "0.0.1-test", "source_commit": "a" * 40, "distribution_sha256": "b" * 64},
            "paths": [
                {
                    "path": "/etc/hostname",
                    "role": "portable_skill",
                    "action": "create",
                    "pre_state": "absent",
                    "expected_sha256": "c" * 64,
                    "planned_at": "2026-12-14T00:00:00Z",
                    "attempt_started_at": None,
                    "completed_at": None,
                    "observed_after": None,
                    "status": "planned",
                }
            ],
        }
        _write_journal(project, journal, create=True)
        report = recover_journal(project)
        self.assertEqual(report["state"], "invalid_journal")
        self.assertEqual(doctor_local(project)["local_consistency"], "invalid")

    def test_journal_changed_during_operation_is_not_overwritten(self) -> None:
        project = self.project("journal-change")
        a = self.dist("a")
        journal = _new_journal("install", plan_install(project, a, None), None)
        _write_journal(project, journal, create=True)
        journal_path = project / ".devflow" / "installation.pending.json"
        journal_path.write_text('{"user":"edit"}', encoding="utf-8")
        with self.assertRaises(DevflowError):
            _write_journal(project, journal, create=False, expected_previous=b"stale-bytes")
        self.assertEqual(journal_path.read_text(encoding="utf-8"), '{"user":"edit"}')

    def test_journal_cannot_claim_metadata_or_duplicate_paths(self) -> None:
        project = self.project("journal-claims")
        a = self.dist("a")
        base = _new_journal("install", plan_install(project, a, None), None)
        metadata_entry = {
            "path": ".devflow/distribution.json",
            "role": "distribution_metadata",
            "action": "create",
            "pre_state": "absent",
            "expected_sha256": a["distribution_sha256"],
            "planned_at": "2026-12-14T00:00:00Z",
            "attempt_started_at": None,
            "completed_at": None,
            "observed_after": None,
            "status": "created_confirmed",
        }
        journal = {**base, "paths": [metadata_entry]}
        _write_journal(project, journal, create=True)
        result = apply_install(project, a["root"], a, resume=True)
        self.assertEqual(result["outcome"], "confirmed_failure")
        self.assertEqual(result["error"]["code"], "INSTALL_JOURNAL_INVALID")
        self.assertFalse((project / ".devflow" / "installation.json").exists())

        (project / ".devflow" / "installation.pending.json").unlink()
        duplicate = {**base, "paths": [base["paths"][0], dict(base["paths"][0])]}
        _write_journal(project, duplicate, create=True)
        result = apply_install(project, a["root"], a, resume=True)
        self.assertEqual(result["outcome"], "confirmed_failure")
        self.assertEqual(result["error"]["code"], "INSTALL_JOURNAL_INVALID")

    def test_hardlinked_payload_is_not_verified_or_deleted(self) -> None:
        project = self.project("hardlink-payload")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        target = project / ".claude" / "skills" / "devflow-status" / "SKILL.md"
        outside = self.temp / "payload-hardlink-outside"
        os.link(target, outside)
        manifest = json.loads((project / ".devflow" / "installation.json").read_text())
        records = verify_installed_files(project, manifest)
        record = next(record for record in records if record["path"] == ".claude/skills/devflow-status/SKILL.md")
        self.assertEqual(record["state"], "unsafe_type")
        self.assertEqual(doctor_local(project)["local_consistency"], "invalid")
        result = apply_uninstall(project, manifest, a["inventory"])
        self.assertEqual(result["outcome"], "partial_success")
        self.assertTrue(target.exists())
        self.assertTrue((project / ".devflow" / "installation.json").exists())

    def test_hardlinked_metadata_is_refused(self) -> None:
        project = self.project("hardlink-metadata")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        manifest_path = project / ".devflow" / "installation.json"
        outside = self.temp / "outside-manifest-hardlink.json"
        os.link(manifest_path, outside)
        report = doctor_local(project)
        self.assertEqual(report["local_consistency"], "invalid")

    def test_manifest_hash_mismatch_is_invalid(self) -> None:
        project = self.project("manifest-drift")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        manifest_path = project / ".devflow" / "installation.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["files"][0]["sha256"] = "0" * 64
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        report = doctor_local(project)
        self.assertEqual(report["local_consistency"], "invalid")

    def test_inventory_path_traversal_rejected(self) -> None:
        copy = self.temp / "dist-traversal"
        shutil.copytree(self.dist_a, copy)
        inventory_path = copy / ".devflow" / "distribution.json"
        inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
        inventory["files"][0]["path"] = "../escape.md"
        inventory_path.write_text(json.dumps(inventory, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
        with self.assertRaises(DevflowError):
            verify_distribution(copy)

    def test_configured_init_uses_observed_identity(self) -> None:
        project = self.project("configured-init")

        class FakeTransport:
            def rest_get(self, path: str) -> dict:
                return {
                    "node_id": "R_test",
                    "id": 123,
                    "full_name": "owner/repo",
                    "default_branch": "main",
                    "visibility": "private",
                    "has_issues": True,
                    "permissions": {"admin": True},
                }

        from unittest.mock import patch

        from devflow.installation_init import init_configured

        with patch("devflow.installation_init.GhTransport", FakeTransport):
            report = init_configured(
                project,
                repository="owner/repo",
                integration_branch=None,
                lifecycle_authority="native_status",
                classification_mode="native_fields",
                risk_field="Risk",
                apply=True,
            )
        self.assertTrue(report["initialized"])
        config = json.loads((project / ".devflow" / "config.json").read_text(encoding="utf-8"))
        self.assertEqual(config["repository"]["id"], "R_test")
        self.assertEqual(config["repository"]["integration_branch"], "main")

    def test_install_does_not_bypass_upgrade(self) -> None:
        project = self.project("install-no-bypass")
        a = self.dist("a")
        b = self.dist("b")
        apply_install(project, a["root"], a)
        old_manifest = json.loads((project / ".devflow" / "installation.json").read_text())
        with self.assertRaises(DevflowError):
            apply_install(project, b["root"], b, old_manifest)
        self.assertEqual(
            json.loads((project / ".devflow" / "installation.json").read_text())["kit"]["version"],
            "0.0.1-test",
        )

    def test_same_pin_reinstall_is_verified_noop(self) -> None:
        project = self.project("install-noop")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        manifest = json.loads((project / ".devflow" / "installation.json").read_text())
        result = apply_install(project, a["root"], a, manifest)
        self.assertEqual(result["outcome"], "confirmed_success")
        self.assertTrue(result["noop"])
        self.assertFalse(result["writes_performed"])

    def test_malicious_existing_manifest_is_not_adopted(self) -> None:
        project = self.project("install-malicious")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        manifest_path = project / ".devflow" / "installation.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["files"].append(
            {
                "path": ".claude/skills/devflow-status/SKILL.md",
                "role": "portable_skill",
                "sha256": "0" * 64,
                "size": 1,
            }
        )
        manifest["files"].sort(key=lambda record: record["path"])
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        before = (project / ".claude" / "skills" / "devflow-status" / "SKILL.md").read_bytes()
        with self.assertRaises(DevflowError):
            apply_install(project, a["root"], a, manifest)
        self.assertEqual((project / ".claude" / "skills" / "devflow-status" / "SKILL.md").read_bytes(), before)

    def test_prior_manifest_must_match_prior_inventory(self) -> None:
        project = self.project("prior-manifest-mismatch")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        target = project / ".claude" / "skills" / "devflow-status" / "SKILL.md"
        target.write_text("user edit claimed by a forged manifest\n", encoding="utf-8")
        manifest = json.loads((project / ".devflow" / "installation.json").read_text())
        record = next(record for record in manifest["files"] if record["path"] == ".claude/skills/devflow-status/SKILL.md")
        record["sha256"] = hash_file(target)
        record["size"] = target.stat().st_size
        with self.assertRaises(DevflowError):
            plan_uninstall(project, manifest, a["inventory"])
        with self.assertRaises(DevflowError):
            plan_upgrade(project, manifest, a["inventory"], self.dist("b"))
        self.assertEqual(target.read_text(encoding="utf-8"), "user edit claimed by a forged manifest\n")

    def test_non_directory_metadata_parent_is_reported(self) -> None:
        project = self.project("devflow-file")
        (project / ".devflow").write_text("not a directory\n", encoding="utf-8")
        report = doctor_local(project)
        self.assertEqual(report["local_consistency"], "invalid")
        self.assertEqual((project / ".devflow").read_text(encoding="utf-8"), "not a directory\n")

    def test_symlinked_devflow_metadata_is_refused(self) -> None:
        project = self.project("symlink-devflow")
        outside = self.temp / "outside-metadata"
        outside.mkdir()
        (project / ".devflow").symlink_to(outside, target_is_directory=True)
        distribution = self.dist("a")
        with self.assertRaises(DevflowError):
            apply_install(project, distribution["root"], distribution)
        self.assertEqual(list(outside.iterdir()), [])

    def test_symlinked_installation_manifest_is_refused(self) -> None:
        project = self.project("symlink-manifest")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        manifest = project / ".devflow" / "installation.json"
        outside = self.temp / "outside-manifest.json"
        manifest.replace(outside)
        manifest.symlink_to(outside)
        manifest_data = json.loads(outside.read_text(encoding="utf-8"))
        with self.assertRaises(DevflowError):
            apply_install(project, a["root"], a, manifest_data)
        self.assertEqual(json.loads(outside.read_text(encoding="utf-8")), manifest_data)

    def test_manifest_appearing_after_preflight_is_not_overwritten(self) -> None:
        from devflow.installation_apply import _write_manifest

        project = self.project("manifest-race")
        (project / ".devflow").mkdir()
        target = project / ".devflow" / "installation.json"
        target.write_text("user manifest", encoding="utf-8")
        with self.assertRaises(DevflowError):
            _write_manifest(project, b'{"schema":"devflow.installation/v1"}', None)
        self.assertEqual(target.read_text(encoding="utf-8"), "user manifest")

    def test_resume_install_after_confirmed_created_file(self) -> None:
        project = self.project("resume-install")
        a = self.dist("a")
        plan = plan_install(project, a, None)
        first = next(item for item in plan["items"] if item["action"] == "create")
        create_no_clobber(project, first["path"], self.dist_a / first["path"])
        journal = _new_journal("install", plan, None)
        entry = next(item for item in journal["paths"] if item["path"] == first["path"])
        entry["status"] = "created_confirmed"
        entry["completed_at"] = "2026-12-14T00:00:00Z"
        entry["observed_after"] = hash_file(project / first["path"])
        _write_journal(project, journal, create=True)
        result = apply_install(project, a["root"], a, resume=True)
        self.assertEqual(result["outcome"], "confirmed_success")
        self.assertIn(first["path"], result["resumed_paths"])
        self.assertFalse((project / ".devflow" / "installation.pending.json").exists())
        manifest = json.loads((project / ".devflow" / "installation.json").read_text())
        self.assertTrue(all(record["state"] == "verified" for record in verify_installed_files(project, manifest)))

    def test_resume_install_after_distribution_metadata_written(self) -> None:
        project = self.project("resume-install-metadata")
        a = self.dist("a")
        plan = plan_install(project, a, None)
        journal = _new_journal("install", plan, None)
        created = [item for item in plan["items"] if item["action"] == "create"]
        for item in created[:2]:
            create_no_clobber(project, item["path"], Path(a["root"]) / item["path"])
            entry = next(entry for entry in journal["paths"] if entry["path"] == item["path"])
            entry["status"] = "created_confirmed"
            entry["completed_at"] = "2026-12-14T00:00:00Z"
            entry["observed_after"] = hash_file(project / item["path"])
        create_no_clobber(project, ".devflow/distribution.json", Path(a["root"]) / ".devflow" / "distribution.json")
        _write_journal(project, journal, create=True)
        result = apply_install(project, a["root"], a, resume=True)
        self.assertEqual(result["outcome"], "confirmed_success")
        self.assertIn(created[0]["path"], result["resumed_paths"])
        self.assertFalse((project / ".devflow" / "installation.pending.json").exists())
        manifest = json.loads((project / ".devflow" / "installation.json").read_text())
        self.assertTrue(all(record["state"] == "verified" for record in verify_installed_files(project, manifest)))

    def test_resume_journal_only_after_completed_install(self) -> None:
        project = self.project("journal-only-install")
        a = self.dist("a")
        journal = _new_journal("install", plan_install(project, a, None), None)
        self.assertEqual(apply_install(project, a["root"], a)["outcome"], "confirmed_success")
        manifest = json.loads((project / ".devflow" / "installation.json").read_text(encoding="utf-8"))
        for entry in journal["paths"]:
            current = project / entry["path"]
            self.assertEqual(hash_file(current), entry["expected_sha256"])
            entry["status"] = "created_confirmed" if entry["action"] == "create" else "replaced_confirmed"
            entry["completed_at"] = "2026-12-14T00:00:00Z"
            entry["observed_after"] = entry["expected_sha256"]
        _write_journal(project, journal, create=True)
        refused = apply_install(project, a["root"], a, manifest, resume=False)
        self.assertEqual(refused["outcome"], "confirmed_failure")
        self.assertTrue((project / ".devflow" / "installation.pending.json").exists())
        result = apply_install(project, a["root"], a, manifest, resume=True)
        self.assertEqual(result["outcome"], "confirmed_success")
        self.assertTrue(result["journal_cleared"])
        self.assertFalse((project / ".devflow" / "installation.pending.json").exists())

    def test_cli_resume_install_after_partial_payload(self) -> None:
        project = self.project("cli-resume-install")
        a = self.dist("a")
        plan = plan_install(project, a, None)
        journal = _new_journal("install", plan, None)
        created = next(item for item in plan["items"] if item["action"] == "create")
        create_no_clobber(project, created["path"], Path(a["root"]) / created["path"])
        entry = next(entry for entry in journal["paths"] if entry["path"] == created["path"])
        entry["status"] = "created_confirmed"
        entry["completed_at"] = "2026-12-14T00:00:00Z"
        entry["observed_after"] = hash_file(project / created["path"])
        _write_journal(project, journal, create=True)
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        run = subprocess.run(
            [
                sys.executable, "-m", "devflow", "install",
                "--project-root", str(project),
                "--source", str(self.dist_a),
                "--version", "0.0.1-test",
                "--source-commit", self.commit_a,
                "--resume-journal", "--apply", "--json",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        report = json.loads(run.stdout)
        self.assertEqual(report["outcome"], "confirmed_success")
        self.assertFalse((project / ".devflow" / "installation.pending.json").exists())

    def test_resume_upgrade_after_confirmed_replacement(self) -> None:
        project = self.project("resume-upgrade")
        a = self.dist("a")
        b = self.dist("b")
        apply_install(project, a["root"], a)
        old_manifest = json.loads((project / ".devflow" / "installation.json").read_text())
        plan = plan_upgrade(project, old_manifest, a["inventory"], b)
        first = next(item for item in plan["items"] if item["action"] == "replace")
        replace_verified(
            project,
            first["path"],
            Path(b["root"]) / first["path"],
            first["expected_old_sha256"],
        )
        journal = _new_journal("upgrade", plan, manifest_bytes(old_manifest))
        entry = next(item for item in journal["paths"] if item["path"] == first["path"])
        entry["status"] = "replaced_confirmed"
        entry["completed_at"] = "2026-12-14T00:00:00Z"
        entry["observed_after"] = hash_file(project / first["path"])
        _write_journal(project, journal, create=True)
        result = apply_upgrade(project, old_manifest, a["inventory"], b["root"], b, resume=True)
        self.assertEqual(result["outcome"], "confirmed_success")
        self.assertIn(first["path"], result["resumed_paths"])
        self.assertEqual(doctor_local(project)["local_consistency"], "valid")

    def test_resume_uninstall_after_confirmed_deletion(self) -> None:
        project = self.project("resume-uninstall")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        manifest = json.loads((project / ".devflow" / "installation.json").read_text())
        plan = plan_uninstall(project, manifest, a["inventory"])
        first = next(item for item in plan["items"] if item["action"] == "delete")
        unlink_verified(project, first["path"], first["sha256"])
        journal = _new_journal("uninstall", plan, manifest_bytes(manifest))
        entry = next(item for item in journal["paths"] if item["path"] == first["path"])
        entry["status"] = "deleted_confirmed"
        entry["completed_at"] = "2026-12-14T00:00:00Z"
        _write_journal(project, journal, create=True)
        result = apply_uninstall(project, manifest, a["inventory"], resume=True)
        self.assertEqual(result["outcome"], "confirmed_success")
        self.assertIn(first["path"], result["resumed_paths"])
        self.assertFalse((project / ".devflow" / "installation.json").exists())

    def test_resume_journal_only_after_completed_upgrade(self) -> None:
        project = self.project("journal-only-upgrade")
        a = self.dist("a")
        b = self.dist("b")
        apply_install(project, a["root"], a)
        old_manifest = json.loads((project / ".devflow" / "installation.json").read_text())
        plan = plan_upgrade(project, old_manifest, a["inventory"], b)
        journal = _new_journal("upgrade", plan, manifest_bytes(old_manifest))
        self.assertEqual(apply_upgrade(project, old_manifest, a["inventory"], b["root"], b)["outcome"], "confirmed_success")
        new_manifest = json.loads((project / ".devflow" / "installation.json").read_text())
        for entry in journal["paths"]:
            current = project / entry["path"]
            if entry["action"] == "delete":
                self.assertFalse(current.exists())
                entry["status"] = "deleted_confirmed"
            else:
                self.assertEqual(hash_file(current), entry["expected_sha256"])
                entry["status"] = "created_confirmed" if entry["action"] == "create" else "replaced_confirmed"
            entry["completed_at"] = "2026-12-14T00:00:00Z"
        _write_journal(project, journal, create=True)
        result = apply_upgrade(project, new_manifest, a["inventory"], b["root"], b, resume=True)
        self.assertEqual(result["outcome"], "confirmed_success")
        self.assertTrue(result["journal_cleared"])
        self.assertFalse((project / ".devflow" / "installation.pending.json").exists())

    def test_resume_uninstall_after_user_resolves_modified_file(self) -> None:
        project = self.project("resume-uninstall-resolved")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        manifest_path = project / ".devflow" / "installation.json"
        target = project / ".claude" / "skills" / "devflow-task" / "SKILL.md"
        original = target.read_bytes()
        target.write_text(target.read_text(encoding="utf-8") + "\nuser edit\n", encoding="utf-8")
        first = apply_uninstall(project, json.loads(manifest_path.read_text()), a["inventory"])
        self.assertEqual(first["outcome"], "partial_success")
        target.write_bytes(original)
        result = apply_uninstall(project, json.loads(manifest_path.read_text()), a["inventory"], resume=True)
        self.assertEqual(result["outcome"], "confirmed_success")
        self.assertFalse((project / ".devflow" / "installation.pending.json").exists())

    def test_cli_resume_journal_only_completed_upgrade(self) -> None:
        project = self.project("cli-journal-only-upgrade")
        a = self.dist("a")
        b = self.dist("b")
        apply_install(project, a["root"], a)
        old_manifest = json.loads((project / ".devflow" / "installation.json").read_text())
        plan = plan_upgrade(project, old_manifest, a["inventory"], b)
        journal = _new_journal("upgrade", plan, manifest_bytes(old_manifest))
        self.assertEqual(apply_upgrade(project, old_manifest, a["inventory"], b["root"], b)["outcome"], "confirmed_success")
        for entry in journal["paths"]:
            current = project / entry["path"]
            if entry["action"] == "delete":
                entry["status"] = "deleted_confirmed"
            else:
                self.assertEqual(hash_file(current), entry["expected_sha256"])
                entry["status"] = "created_confirmed" if entry["action"] == "create" else "replaced_confirmed"
            entry["completed_at"] = "2026-12-14T00:00:00Z"
        _write_journal(project, journal, create=True)
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        run = subprocess.run(
            [
                sys.executable, "-m", "devflow", "upgrade",
                "--project-root", str(project),
                "--source", str(self.dist_b),
                "--version", "0.0.2-test",
                "--source-commit", self.commit_b,
                "--prior-source", str(self.dist_a),
                "--resume-journal", "--apply", "--json",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        report = json.loads(run.stdout)
        self.assertTrue(report["journal_cleared"])
        self.assertFalse((project / ".devflow" / "installation.pending.json").exists())

    def test_cli_resume_uninstall_requires_apply(self) -> None:
        project = self.project("cli-resume-uninstall-gate")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        manifest = json.loads((project / ".devflow" / "installation.json").read_text())
        journal = _new_journal("uninstall", plan_uninstall(project, manifest, a["inventory"]), manifest_bytes(manifest))
        self.assertEqual(apply_uninstall(project, manifest, a["inventory"])["outcome"], "confirmed_success")
        for entry in journal["paths"]:
            entry["status"] = "deleted_confirmed"
            entry["completed_at"] = "2026-12-14T00:00:00Z"
        _write_journal(project, journal, create=True)
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        base = [
            sys.executable, "-m", "devflow", "uninstall",
            "--project-root", str(project), "--prior-source", str(self.dist_a),
        ]
        dry = subprocess.run(base + ["--resume-journal", "--json"], cwd=ROOT, capture_output=True, text=True, env=env, check=False)
        self.assertEqual(dry.returncode, 0, dry.stderr)
        self.assertEqual(json.loads(dry.stdout)["outcome"], "dry_run")
        self.assertTrue((project / ".devflow" / "installation.pending.json").exists())
        applied = subprocess.run(base + ["--resume-journal", "--apply", "--json"], cwd=ROOT, capture_output=True, text=True, env=env, check=False)
        self.assertEqual(applied.returncode, 0, applied.stderr)
        self.assertFalse((project / ".devflow" / "installation.pending.json").exists())

    def test_cli_upgrade_requires_explicit_prior_baseline(self) -> None:
        project = self.project("cli-upgrade-baseline")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        run = subprocess.run(
            [
                sys.executable, "-m", "devflow", "upgrade",
                "--project-root", str(project), "--source", str(self.dist_b),
                "--version", "0.2.0-test-b", "--source-commit", self.commit_b,
                "--json",
            ],
            cwd=ROOT, capture_output=True, text=True, env=env, check=False,
        )
        self.assertEqual(run.returncode, 2, run.stderr)
        self.assertEqual(json.loads(run.stdout)["error"]["code"], "INSTALL_SOURCE_UNVERIFIED")

    def test_cli_upgrade_refuses_forged_manifest_records(self) -> None:
        project = self.project("cli-forged-upgrade")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        target = project / ".claude" / "skills" / "devflow-status" / "SKILL.md"
        target.write_text("user edit claimed by forged upgrade manifest\n", encoding="utf-8")
        manifest_path = project / ".devflow" / "installation.json"
        manifest = json.loads(manifest_path.read_text())
        record = next(record for record in manifest["files"] if record["path"] == ".claude/skills/devflow-status/SKILL.md")
        record["sha256"] = hash_file(target)
        record["size"] = target.stat().st_size
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        run = subprocess.run(
            [
                sys.executable, "-m", "devflow", "upgrade",
                "--project-root", str(project), "--source", str(self.dist_b),
                "--version", "0.2.0-test-b", "--source-commit", self.commit_b,
                "--prior-source", str(self.dist_a), "--apply", "--json",
            ],
            cwd=ROOT, capture_output=True, text=True, env=env, check=False,
        )
        self.assertEqual(run.returncode, 2, run.stderr)
        self.assertEqual(json.loads(run.stdout)["error"]["code"], "INSTALL_INVENTORY_MISMATCH")
        self.assertEqual(target.read_text(encoding="utf-8"), "user edit claimed by forged upgrade manifest\n")

    def test_uninstall_resume_rejects_action_status_mismatch(self) -> None:
        project = self.project("resume-uninstall-mismatch")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        manifest = json.loads((project / ".devflow" / "installation.json").read_text())
        journal = _new_journal("uninstall", plan_uninstall(project, manifest, a["inventory"]), manifest_bytes(manifest))
        for entry in journal["paths"]:
            entry["status"] = "replaced_confirmed"
            entry["completed_at"] = "2026-12-14T00:00:00Z"
            entry["observed_after"] = entry["expected_sha256"]
        _write_journal(project, journal, create=True)
        result = apply_uninstall(project, manifest, a["inventory"], resume=True)
        self.assertEqual(result["outcome"], "confirmed_failure")
        self.assertEqual(result["error"]["code"], "INSTALL_JOURNAL_INVALID")
        self.assertTrue((project / ".devflow" / "installation.json").exists())
        self.assertTrue((project / ".devflow" / "installation.pending.json").exists())
        self.assertTrue((project / ".claude" / "skills" / "devflow-status" / "SKILL.md").exists())

    def test_uninstall_resume_does_not_skip_payload_via_forged_create_status(self) -> None:
        project = self.project("resume-uninstall-skip")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        manifest = json.loads((project / ".devflow" / "installation.json").read_text())
        journal = _new_journal("uninstall", plan_uninstall(project, manifest, a["inventory"]), manifest_bytes(manifest))
        entry = journal["paths"][0]
        entry["action"] = "create"
        entry["status"] = "created_confirmed"
        entry["completed_at"] = "2026-12-14T00:00:00Z"
        entry["observed_after"] = entry["expected_sha256"]
        _write_journal(project, journal, create=True)
        result = apply_uninstall(project, manifest, a["inventory"], resume=True)
        self.assertEqual(result["outcome"], "partial_success")
        self.assertEqual(result["error"], "INSTALL_RECOVERY_REQUIRED")
        self.assertTrue((project / ".devflow" / "installation.json").exists())
        self.assertTrue((project / entry["path"]).exists())

    def test_resume_unknown_journal_is_blocked(self) -> None:
        project = self.project("resume-unknown")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        manifest = json.loads((project / ".devflow" / "installation.json").read_text())
        journal = {
            "schema": "devflow.installation-journal/v1",
            "operation_id": "test",
            "operation": "install",
            "started_at": "2026-12-14T00:00:00Z",
            "previous_manifest_sha256": None,
            "target": {"version": a["version"], "source_commit": a["source_commit"], "distribution_sha256": a["distribution_sha256"]},
            "paths": [
                {
                    "path": ".claude/skills/devflow-status/SKILL.md",
                    "role": "portable_skill",
                    "action": "create",
                    "pre_state": "absent",
                    "expected_sha256": a["files"][0]["sha256"],
                    "planned_at": "2026-12-14T00:00:00Z",
                    "attempt_started_at": "2026-12-14T00:00:01Z",
                    "completed_at": None,
                    "observed_after": None,
                    "status": "unknown",
                }
            ],
        }
        _write_journal(project, journal, create=True)
        result = apply_install(project, a["root"], a, resume=True)
        self.assertEqual(result["outcome"], "confirmed_failure")
        self.assertEqual(result["error"]["code"], "INSTALL_RECOVERY_REQUIRED")

    def test_cli_install_over_existing_version_refuses(self) -> None:
        project = self.project("cli-install-existing")
        a = self.dist("a")
        b = self.dist("b")
        apply_install(project, a["root"], a)
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        run = subprocess.run(
            [
                sys.executable,
                "-m",
                "devflow",
                "install",
                "--project-root",
                str(project),
                "--source",
                str(self.dist_b),
                "--version",
                "0.0.2-test",
                "--source-commit",
                self.commit_b,
                "--apply",
                "--json",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(run.returncode, 2, run.stderr)
        report = json.loads(run.stdout)
        self.assertEqual(report["outcome"], "confirmed_failure")
        manifest = json.loads((project / ".devflow" / "installation.json").read_text())
        self.assertEqual(manifest["kit"]["version"], "0.0.1-test")

    def test_operation_level_manifest_race_is_not_overwritten(self) -> None:
        from unittest.mock import patch

        project = self.project("manifest-race-operation")
        distribution = self.dist("a")
        real = __import__("devflow.installation_plan", fromlist=["plan_install"]).plan_install

        def racing_plan(*args, **kwargs):
            plan = real(*args, **kwargs)
            metadata = project / ".devflow"
            metadata.mkdir(parents=True, exist_ok=True)
            (metadata / "installation.json").write_text("user manifest", encoding="utf-8")
            return plan

        with patch("devflow.installation_apply.plan_install", racing_plan):
            result = apply_install(project, distribution["root"], distribution)
        self.assertNotEqual(result["outcome"], "confirmed_success")
        self.assertEqual((project / ".devflow" / "installation.json").read_text(encoding="utf-8"), "user manifest")

    def test_manifest_write_failure_reports_metadata_boundary(self) -> None:
        from unittest.mock import patch

        project = self.project("manifest-write-failure")
        a = self.dist("a")

        def fail(*args, **kwargs):
            raise DevflowError("INSTALL_PARTIAL", "injected manifest write failure", {})

        with patch("devflow.installation_apply._write_manifest", fail):
            result = apply_install(project, a["root"], a)
        self.assertIn(result["outcome"], {"partial_success", "unknown"})
        self.assertEqual(result["metadata_boundary"], "unknown")
        self.assertTrue((project / ".devflow" / "installation.pending.json").exists())
        self.assertFalse((project / ".devflow" / "installation.json").exists())

    def test_install_failure_preserves_partial_journal(self) -> None:
        project = self.project("install-failure")
        distribution = self.dist("a")
        real = __import__("devflow.installation_apply", fromlist=["create_no_clobber"]).create_no_clobber
        calls = {"count": 0}

        def flaky(*args, **kwargs):
            calls["count"] += 1
            if calls["count"] == 3:
                from devflow.errors import INSTALL_CONFLICT

                raise DevflowError(INSTALL_CONFLICT, "injected failure", {})
            return real(*args, **kwargs)

        from unittest.mock import patch

        with patch("devflow.installation_apply.create_no_clobber", flaky):
            result = apply_install(project, distribution["root"], distribution)
        self.assertIn(result["outcome"], {"partial_success", "unknown"})
        self.assertGreaterEqual(len(result["applied"]), 2)
        self.assertTrue(result["unknown_paths"])
        self.assertTrue(result["not_attempted"])
        journal = recover_journal(project)
        self.assertEqual(journal["state"], "operation_incomplete")
        self.assertTrue(any(item["observed_state"] == "unknown" for item in journal["paths"]))
        self.assertFalse((project / ".devflow" / "installation.json").exists())
        retry = apply_install(project, distribution["root"], distribution)
        self.assertEqual(retry["outcome"], "confirmed_failure")
        self.assertTrue((project / ".devflow" / "installation.pending.json").exists())

    def test_upgrade_failure_keeps_journal(self) -> None:
        project = self.project("upgrade-failure")
        a = self.dist("a")
        b = self.dist("b")
        apply_install(project, a["root"], a)
        old_manifest = json.loads((project / ".devflow" / "installation.json").read_text(encoding="utf-8"))
        real = __import__("devflow.installation_apply", fromlist=["replace_verified"]).replace_verified
        calls = {"count": 0}

        def flaky(*args, **kwargs):
            calls["count"] += 1
            if calls["count"] == 1:
                from devflow.errors import INSTALL_CONFLICT

                raise DevflowError(INSTALL_CONFLICT, "injected replace failure", {})
            return real(*args, **kwargs)

        from unittest.mock import patch

        with patch("devflow.installation_apply.replace_verified", flaky):
            result = apply_upgrade(project, old_manifest, a["inventory"], b["root"], b)
        self.assertIn(result["outcome"], {"partial_success", "unknown"})
        self.assertTrue((project / ".devflow" / "installation.pending.json").exists())

    def test_uninstall_failure_retains_manifest(self) -> None:
        project = self.project("uninstall-failure")
        a = self.dist("a")
        apply_install(project, a["root"], a)
        manifest = json.loads((project / ".devflow" / "installation.json").read_text(encoding="utf-8"))
        real = __import__("devflow.installation_apply", fromlist=["unlink_verified"]).unlink_verified
        calls = {"count": 0}

        def flaky(*args, **kwargs):
            calls["count"] += 1
            if calls["count"] == 2:
                from devflow.errors import INSTALL_CONFLICT

                raise DevflowError(INSTALL_CONFLICT, "injected unlink failure", {})
            return real(*args, **kwargs)

        from unittest.mock import patch

        with patch("devflow.installation_apply.unlink_verified", flaky):
            result = apply_uninstall(project, manifest, a["inventory"])
        self.assertIn(result["outcome"], {"partial_success", "unknown"})
        self.assertTrue((project / ".devflow" / "installation.json").exists())
        self.assertTrue((project / ".devflow" / "installation.pending.json").exists())


if __name__ == "__main__":
    unittest.main()
