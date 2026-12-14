"""Deterministic tests for distribution and installation contracts."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from devflow.distribution import (
    build_distribution,
    load_prior_inventory,
    verify_distribution,
    verify_installed_distribution,
)
from devflow.errors import DevflowError
from devflow.installation_contract import (
    MAX_AGGREGATE_SIZE,
    MAX_FILES,
    canonical_json_bytes,
    parse_json_bytes,
    validate_config_rel_path,
    validate_file_records,
    validate_rel_path,
)
from devflow.installation_manifest import validate_manifest
from tests.installation_fixtures import make_git_source


ROOT = Path(__file__).resolve().parents[1]


class ContractTests(unittest.TestCase):
    def test_path_policy(self) -> None:
        for path in (
            ".claude/skills/devflow-status/SKILL.md",
            ".claude/skills/_shared/references/risk-matrix.md",
            ".devflow/kit/devflow/cli.py",
            ".devflow/bin/devflow.py",
            ".devflow/LICENSE",
        ):
            self.assertEqual(validate_rel_path(path), path)
        for path in (
            "/abs",
            "../escape",
            "C:/drive",
            ".devflow/config.json",
            ".devflow/installation.json",
            ".devflow/installation.pending.json",
            ".claude/skills",
            ".claude/skills/devflow-status/tool.py",
            ".git/config",
        ):
            with self.subTest(path=path), self.assertRaises(DevflowError):
                validate_rel_path(path)

    def test_config_path_policy(self) -> None:
        self.assertEqual(validate_config_rel_path(".devflow/config.json"), ".devflow/config.json")
        for path in (".devflow/installation.json", "config.json", "../x.json", ".devflow/x.txt"):
            with self.subTest(path=path), self.assertRaises(DevflowError):
                validate_config_rel_path(path)

    def test_strict_json_duplicates_and_oversize(self) -> None:
        with self.assertRaises(DevflowError):
            parse_json_bytes(b'{"a":1,"a":2}', "test")
        with self.assertRaises(DevflowError):
            parse_json_bytes(b"{" + b"x" * (65 * 1024) + b"}", "test")

    def test_manifest_shape_and_inventory_match(self) -> None:
        records = [
            {"path": ".devflow/bin/devflow.py", "role": "launcher", "sha256": "a" * 64, "size": 1},
            {"path": ".devflow/distribution.json", "role": "distribution_metadata", "sha256": "b" * 64, "size": 2},
        ]
        data = {
            "schema": "devflow.installation/v1",
            "kit": {"version": "0.0.1", "source_commit": "c" * 40, "distribution_sha256": "b" * 64},
            "installed_at": "2026-12-14T00:00:00Z",
            "files": records,
        }
        manifest = validate_manifest(data)
        self.assertEqual(manifest["kit"]["version"], "0.0.1")

    def test_manifest_rejects_case_collision(self) -> None:
        records = [
            {"path": ".devflow/bin/devflow.py", "role": "launcher", "sha256": "a" * 64, "size": 1},
            {"path": ".devflow/BIN/devflow.py", "role": "launcher", "sha256": "b" * 64, "size": 1},
        ]
        with self.assertRaises(DevflowError):
            validate_file_records(records, include_distribution_metadata=True)

    def test_canonical_bytes_are_stable(self) -> None:
        value = {"b": 1, "a": [2, 3]}
        self.assertEqual(canonical_json_bytes(value), canonical_json_bytes({"a": [2, 3], "b": 1}))


class DistributionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = Path(tempfile.mkdtemp(prefix="devflow-install-test-"))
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
        import shutil

        shutil.rmtree(cls.temp, ignore_errors=True)

    def test_prior_inventory_and_installed_tree_errors_are_typed(self) -> None:
        bad = self.temp / "bad-inventory.json"
        bad.write_text('{"schema": "devflow.distribution/v0"}', encoding="utf-8")
        with self.assertRaises(DevflowError) as raised:
            load_prior_inventory(bad)
        self.assertEqual(raised.exception.code, "INSTALL_SCHEMA_UNSUPPORTED")

        copy = self.temp / "dist-missing-file"
        shutil.copytree(self.dist_a, copy)
        (copy / ".claude" / "skills" / "devflow-status" / "SKILL.md").unlink()
        with self.assertRaises(DevflowError) as missing:
            verify_installed_distribution(copy)
        self.assertEqual(missing.exception.code, "INSTALL_FILE_MISSING")

    def test_verify_and_determinism(self) -> None:
        first = verify_distribution(self.dist_a, version="0.0.1-test", source_commit=self.commit_a)
        second = verify_distribution(self.dist_a, version="0.0.1-test", source_commit=self.commit_a)
        self.assertEqual(first["distribution_sha256"], second["distribution_sha256"])
        self.assertGreater(len(first["files"]), 50)

    def test_verify_rejects_extra_file(self) -> None:
        import shutil

        copy = self.temp / "dist-extra"
        shutil.copytree(self.dist_a, copy)
        (copy / ".devflow" / "unlisted.txt").write_text("x", encoding="utf-8")
        with self.assertRaises(DevflowError):
            verify_distribution(copy, version="0.0.1-test", source_commit=self.commit_a)

    def test_verify_rejects_pin_mismatch(self) -> None:
        with self.assertRaises(DevflowError):
            verify_distribution(self.dist_a, version="9.9.9", source_commit=self.commit_a)

    def test_verify_requires_expected_digest_when_supplied(self) -> None:
        verified = verify_distribution(self.dist_a)
        verify_distribution(self.dist_a, expected_digest=verified["distribution_sha256"])
        with self.assertRaises(DevflowError):
            verify_distribution(self.dist_a, expected_digest="0" * 64)

    def test_build_rejects_secret_like_content(self) -> None:
        def mutate(source: Path) -> None:
            (source / "skills" / "devflow-status" / "SKILL.md").write_text(
                (source / "skills" / "devflow-status" / "SKILL.md").read_text(encoding="utf-8")
                + "\nghp_" + "a" * 30 + "\n",
                encoding="utf-8",
            )

        source, commit = make_git_source(self.temp, "source-secret", mutate)
        with self.assertRaises(DevflowError):
            build_distribution(source, self.temp / "dist-secret", "0.0.3-test", commit)

    def test_build_rejects_nonexistent_or_wrong_head_commit(self) -> None:
        source_a, commit_a = make_git_source(self.temp, "source-head-a")
        source_b = self.temp / "source-head-a"
        (source_b / "skills" / "devflow-status" / "SKILL.md").write_text(
            (source_b / "skills" / "devflow-status" / "SKILL.md").read_text(encoding="utf-8") + "\n<!-- second -->\n",
            encoding="utf-8",
        )
        commit_b = __import__("tests.installation_fixtures", fromlist=["commit_all"]).commit_all(source_b, "second")
        self.assertNotEqual(commit_a, commit_b)
        with self.assertRaises(DevflowError):
            build_distribution(source_a, self.temp / "dist-wrong-head", "0.0.3-test", commit_a)
        with self.assertRaises(DevflowError):
            build_distribution(source_a, self.temp / "dist-missing-head", "0.0.3-test", "f" * 40)

    def test_build_uses_commit_bytes_not_dirty_worktree(self) -> None:
        source, commit = make_git_source(self.temp, "source-dirty")
        skill = source / "skills" / "devflow-status" / "SKILL.md"
        committed = skill.read_text(encoding="utf-8")
        skill.write_text(committed + "\n<!-- uncommitted dirty edit -->\n", encoding="utf-8")
        output = self.temp / "dist-dirty"
        build_distribution(source, output, "0.0.4-test", commit)
        installed = output / ".claude" / "skills" / "devflow-status" / "SKILL.md"
        self.assertEqual(installed.read_text(encoding="utf-8"), committed)
        self.assertNotIn("uncommitted dirty edit", installed.read_text(encoding="utf-8"))

    def test_build_rejects_unexpected_payload_path(self) -> None:
        def mutate(source: Path) -> None:
            (source / "devflow" / "unexpected.txt").write_text("unexpected\n", encoding="utf-8")

        source, commit = make_git_source(self.temp, "source-unexpected", mutate)
        with self.assertRaises(DevflowError):
            build_distribution(source, self.temp / "dist-unexpected", "0.0.6-test", commit)

    def test_build_rejects_unsafe_source_path_component(self) -> None:
        def mutate(source: Path) -> None:
            (source / "skills" / "devflow-status" / "evil\\name.md").write_text("x\n", encoding="utf-8")

        source, commit = make_git_source(self.temp, "source-bad-path", mutate)
        with self.assertRaises(DevflowError):
            build_distribution(source, self.temp / "dist-bad-path", "0.0.7-test", commit)

    def test_build_rejects_cache_credential_and_binary_payloads(self) -> None:
        cases = (
            ("leak-pem", "skills/devflow-status/leaked.pem", b"-----BEGIN RSA PRIVATE KEY-----\n"),
            ("leak-bin", "skills/devflow-status/payload.bin", b"\x00ghp_" + b"a" * 30),
            ("leak-pyc", "skills/devflow-status/__pycache__/payload.pyc", b"\x00\x01binary"),
            ("leak-cache-md", "skills/devflow-status/__pycache__/payload.md", b"cached markdown\n"),
            ("leak-utf8", "skills/devflow-status/notes.md", b"\xff\xfe\x00not utf-8"),
            ("leak-hidden", "skills/devflow-status/.env.md", b"ghp_" + b"a" * 30),
        )
        for name, relative, content in cases:
            def mutate(source: Path, relative: str = relative, content: bytes = content) -> None:
                target = source / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)

            with self.subTest(name=name):
                source, commit = make_git_source(self.temp, "source-" + name, mutate)
                with self.assertRaises(DevflowError):
                    build_distribution(source, self.temp / ("dist-" + name), "0.0.10-test", commit)

    def test_build_enforces_payload_caps_before_reading_blobs(self) -> None:
        from unittest.mock import patch

        from devflow import distribution as distribution_module

        source, commit = make_git_source(self.temp, "source-caps")
        calls: list[tuple] = []
        original = distribution_module._git

        def counting(*args, **kwargs):
            if len(args) > 1 and args[1] == "cat-file":
                calls.append(args)
            return original(*args, **kwargs)

        for attribute, limit, output in (
            ("MAX_AGGREGATE_SIZE", 1024, self.temp / "dist-size-cap"),
            ("MAX_FILES", 2, self.temp / "dist-count-cap"),
        ):
            calls.clear()
            with patch.object(distribution_module, attribute, limit), patch("devflow.distribution._git", counting):
                with self.assertRaises(DevflowError):
                    build_distribution(source, output, "0.0.9-test", commit)
            self.assertEqual(calls, [], attribute)
            self.assertFalse(output.exists())

    def test_build_rejects_source_symlink(self) -> None:
        def mutate(source: Path) -> None:
            (source / "skills" / "devflow-status" / "evil-link").symlink_to("/etc/passwd")

        source, commit = make_git_source(self.temp, "source-symlink", mutate)
        with self.assertRaises(DevflowError):
            build_distribution(source, self.temp / "dist-symlink", "0.0.5-test", commit)


class ManifestDocumentTests(unittest.TestCase):
    def test_unknown_field_and_unsupported_schema(self) -> None:
        with self.assertRaises(DevflowError):
            validate_manifest({"schema": "devflow.installation/v2"})
        with self.assertRaises(DevflowError):
            validate_manifest(
                {
                    "schema": "devflow.installation/v1",
                    "kit": {},
                    "installed_at": "2026-12-14T00:00:00Z",
                    "files": [],
                    "extra": True,
                }
            )


if __name__ == "__main__":
    unittest.main()
