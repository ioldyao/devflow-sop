from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from devflow.cli import main
from devflow.config import config_path_for_root, no_policy_config, validate_config
from devflow.identity import resolve_identity
from tests.support import fixture_text, load_fixture, standard_transport, valid_config


def other_repo_payload():
    return {
        "id": 999,
        "node_id": "R_other",
        "full_name": "other/repo",
        "default_branch": "main",
        "visibility": "public",
        "has_issues": True,
    }


class ConfigPathTests(unittest.TestCase):
    def test_default_config_is_relative_to_repo_root(self):
        self.assertEqual(
            config_path_for_root("/work/tree"),
            Path("/work/tree/.devflow/config.json"),
        )

    def test_explicit_config_wins(self):
        self.assertEqual(
            config_path_for_root("/work/tree", "/tmp/custom.json"),
            Path("/tmp/custom.json"),
        )

    def test_config_command_finds_repo_root_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_dir = Path(tmp) / ".devflow"
            config_dir.mkdir()
            (config_dir / "config.json").write_text(fixture_text("config/valid.json"), encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = main(["config", "validate", "--repo-root", tmp, "--json"])
            self.assertEqual(code, 0)
            self.assertTrue(json.loads(output.getvalue())["valid"])


class PolicyTests(unittest.TestCase):
    def test_explicit_target_reports_policy_mismatch_without_policy_error(self):
        transport = standard_transport()
        transport.routes["/repos/other/repo"] = other_repo_payload()
        identity = resolve_identity(transport, valid_config(), explicit_repo="other/repo")
        self.assertFalse(identity.policy_match)
        self.assertEqual(identity.policy_mismatch["code"], "POLICY_REPOSITORY_MISMATCH")

    def test_status_refuses_mismatched_explicit_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(fixture_text("config/valid.json"), encoding="utf-8")
            transport = standard_transport()
            transport.routes["/repos/other/repo"] = other_repo_payload()
            output = io.StringIO()
            with patch("devflow.cli.GhTransport", return_value=transport):
                with contextlib.redirect_stdout(output):
                    code = main(
                        [
                            "status",
                            "--config",
                            str(path),
                            "--repo",
                            "other/repo",
                            "--issue",
                            "42",
                            "--json",
                        ]
                    )
            self.assertEqual(code, 3)
            payload = json.loads(output.getvalue())
            self.assertEqual(payload["error"]["code"], "IDENTITY_MISMATCH")

    def test_no_policy_mode_does_not_apply_mismatched_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(fixture_text("config/valid.json"), encoding="utf-8")
            transport = standard_transport()
            transport.routes.update(
                {
                    "/repos/other/repo": other_repo_payload(),
                    "/repos/other/repo/planning-statuses": [],
                    "/repos/other/repo/issue-types": [],
                    "/repos/other/repo/labels": [],
                }
            )
            transport.graphql_routes["issue_fields"] = {"repository": {"issueFields": {"totalCount": 0}}}
            transport.graphql_routes["projects"] = {"repository": {"projectsV2": {"totalCount": 0}}}
            output = io.StringIO()
            with patch("devflow.cli.GhTransport", return_value=transport):
                with contextlib.redirect_stdout(output):
                    code = main(
                        [
                            "capabilities",
                            "--config",
                            str(path),
                            "--repo",
                            "other/repo",
                            "--no-policy",
                            "--json",
                        ]
                    )
            self.assertEqual(code, 0)
            payload = json.loads(output.getvalue())
            self.assertEqual(payload["policy_mode"], "raw")
            self.assertIsNone(payload["authority"]["lifecycle"])
            self.assertFalse(payload["board_levels"]["lifecycle_available"])

    def test_raw_lifecycle_does_not_claim_native_authority(self):
        from devflow.normalize import normalize_lifecycle

        issue = load_fixture("github/issue.json")
        lifecycle = normalize_lifecycle(issue, None)
        self.assertEqual(lifecycle["authority"], "none")
        self.assertEqual(lifecycle["state"], "In progress")
        self.assertEqual(lifecycle["source"], "raw_native_status")

    def test_no_policy_config_is_explicit(self):
        config = no_policy_config("x")
        self.assertEqual(config.policy_mode, "raw")
        self.assertFalse(config.valid)
        self.assertIsNone(config.effective)


if __name__ == "__main__":
    unittest.main()
