"""Deterministic tests for distribution and installation contracts."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from devflow.distribution import build_distribution, verify_distribution
from devflow.errors import DevflowError
from devflow.installation_contract import (
    canonical_json_bytes,
    parse_json_bytes,
    validate_config_rel_path,
    validate_file_records,
    validate_rel_path,
)
from devflow.installation_manifest import validate_manifest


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
        cls.dist_a = cls.temp / "dist-a"
        build_distribution(ROOT, cls.dist_a, "0.0.1-test", "a" * 40)
        cls.dist_b = cls.temp / "dist-b"
        source_b = cls.temp / "source-b"
        import shutil

        shutil.copytree(ROOT / "devflow", source_b / "devflow")
        shutil.copytree(ROOT / "skills", source_b / "skills")
        shutil.copyfile(ROOT / "LICENSE", source_b / "LICENSE")
        shutil.copyfile(ROOT / "THIRD_PARTY_NOTICES.md", source_b / "THIRD_PARTY_NOTICES.md")
        (source_b / "skills" / "devflow-status" / "SKILL.md").write_text(
            (source_b / "skills" / "devflow-status" / "SKILL.md").read_text(encoding="utf-8") + "\n<!-- v2 -->\n",
            encoding="utf-8",
        )
        (source_b / "skills" / "devflow-review" / "references" / "finding-dispositions.md").unlink()
        build_distribution(source_b, cls.dist_b, "0.0.2-test", "b" * 40)

    @classmethod
    def tearDownClass(cls) -> None:
        import shutil

        shutil.rmtree(cls.temp, ignore_errors=True)

    def test_verify_and_determinism(self) -> None:
        first = verify_distribution(self.dist_a, version="0.0.1-test", source_commit="a" * 40)
        second = verify_distribution(self.dist_a, version="0.0.1-test", source_commit="a" * 40)
        self.assertEqual(first["distribution_sha256"], second["distribution_sha256"])
        self.assertGreater(len(first["files"]), 50)

    def test_verify_rejects_extra_file(self) -> None:
        import shutil

        copy = self.temp / "dist-extra"
        shutil.copytree(self.dist_a, copy)
        (copy / ".devflow" / "unlisted.txt").write_text("x", encoding="utf-8")
        with self.assertRaises(DevflowError):
            verify_distribution(copy, version="0.0.1-test", source_commit="a" * 40)

    def test_verify_rejects_pin_mismatch(self) -> None:
        with self.assertRaises(DevflowError):
            verify_distribution(self.dist_a, version="9.9.9", source_commit="a" * 40)

    def test_build_rejects_secret_like_content(self) -> None:
        import shutil

        source = self.temp / "source-secret"
        shutil.copytree(ROOT / "devflow", source / "devflow")
        shutil.copytree(ROOT / "skills", source / "skills")
        shutil.copyfile(ROOT / "LICENSE", source / "LICENSE")
        shutil.copyfile(ROOT / "THIRD_PARTY_NOTICES.md", source / "THIRD_PARTY_NOTICES.md")
        (source / "skills" / "devflow-status" / "SKILL.md").write_text(
            (source / "skills" / "devflow-status" / "SKILL.md").read_text(encoding="utf-8")
            + "\nghp_" + "a" * 30 + "\n",
            encoding="utf-8",
        )
        with self.assertRaises(DevflowError):
            build_distribution(source, self.temp / "dist-secret", "0.0.3-test", "c" * 40)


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
