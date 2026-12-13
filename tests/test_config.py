from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from devflow.config import load_config, validate_config
from devflow.errors import CONFIG_INVALID, DevflowError
from tests.support import fixture_text, load_fixture


class ConfigTests(unittest.TestCase):
    def test_valid_config_has_effective_view(self):
        result = validate_config(load_fixture("config/valid.json"))
        self.assertTrue(result.valid)
        self.assertEqual(result.effective["repository"]["id"], "R_test")
        self.assertEqual(result.effective["lifecycle_authority"], "native_status")
        self.assertEqual(result.effective["classification"]["mode"], "native_fields")
        self.assertEqual(result.effective["board"]["tier"], "native")

    def test_unknown_field_is_preserved_and_reported(self):
        raw = load_fixture("config/unknown-field.json")
        result = validate_config(raw)
        self.assertTrue(result.valid)
        self.assertTrue(any("unknown field: experimental" in warning for warning in result.warnings))
        self.assertIn("experimental", result.raw)
        self.assertNotIn("experimental", result.effective)

    def test_invalid_config_reports_errors(self):
        result = validate_config(load_fixture("config/invalid.json"))
        self.assertFalse(result.valid)
        self.assertIsNone(result.effective)
        joined = "\n".join(result.errors)
        self.assertIn("missing schema", joined)
        self.assertIn("missing repository.id", joined)
        self.assertIn("invalid lifecycle_authority", joined)
        self.assertIn("invalid classification.mode", joined)
        self.assertIn("invalid board.tier", joined)

    def test_config_missing_is_reported(self):
        result = load_config("/tmp/definitely-not-a-devflow-config.json")
        self.assertFalse(result.valid)
        self.assertTrue(any("config not found" in error for error in result.errors))

    def test_loader_does_not_rewrite_user_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(fixture_text("config/valid.json"), encoding="utf-8")
            before = path.read_bytes()
            result = load_config(path)
            after = path.read_bytes()
            self.assertTrue(result.valid)
            self.assertEqual(before, after)


    def test_bad_json_types_return_errors_not_exceptions(self):
        variants = [
            [],
            {**load_fixture("config/valid.json"), "repository": []},
            {**load_fixture("config/valid.json"), "classification": []},
            {**load_fixture("config/valid.json"), "board": "native"},
            {**load_fixture("config/valid.json"), "providers": []},
            {**load_fixture("config/valid.json"), "docs": []},
            {**load_fixture("config/valid.json"), "lifecycle_authority": ["native_status"]},
            {**load_fixture("config/valid.json"), "classification": {"mode": ["native_fields"]}},
            {**load_fixture("config/valid.json"), "board": {"tier": {"native": True}}},
            {**load_fixture("config/valid.json"), "repository": {"id": "R", "full_name": ["owner/repo"], "integration_branch": "main"}},
        ]
        for raw in variants:
            with self.subTest(raw=raw):
                result = validate_config(raw)
                self.assertFalse(result.valid)
                self.assertTrue(result.errors)

    def test_risk_options_must_be_unique(self):
        raw = load_fixture("config/valid.json")
        raw["classification"]["risk_options"] = {
            "lightweight": "Same",
            "standard": "same",
            "high": "High-risk",
        }
        result = validate_config(raw)
        self.assertFalse(result.valid)
        self.assertTrue(any("must be unique" in error for error in result.errors))


    def test_partial_risk_options_cannot_duplicate_defaults(self):
        raw = load_fixture("config/valid.json")
        raw["classification"]["risk_options"] = {"lightweight": "Standard"}
        result = validate_config(raw)
        self.assertFalse(result.valid)
        self.assertTrue(any("merged values must be unique" in error for error in result.errors))

    def test_partial_risk_options_with_unique_values_are_valid(self):
        raw = load_fixture("config/valid.json")
        raw["classification"]["risk_options"] = {"lightweight": "Low"}
        result = validate_config(raw)
        self.assertTrue(result.valid, result.errors)
        self.assertEqual(result.effective["classification"]["risk_options"]["lightweight"], "Low")
        self.assertEqual(result.effective["classification"]["risk_options"]["standard"], "Standard")

    def test_full_name_must_be_owner_repo(self):
        raw = load_fixture("config/valid.json")
        raw["repository"]["full_name"] = "not a repository"
        result = validate_config(raw)
        self.assertFalse(result.valid)
        self.assertTrue(any("repository.full_name" in error for error in result.errors))

    def test_projects_owner_and_number_are_paired(self):
        raw = load_fixture("config/valid.json")
        raw["board"] = {"tier": "projects", "project_owner": "owner"}
        result = validate_config(raw)
        self.assertFalse(result.valid)
        self.assertTrue(any("both project_owner and project_number" in error for error in result.errors))

    def test_invalid_project_number_is_rejected(self):
        raw = load_fixture("config/valid.json")
        raw["board"] = {"tier": "projects", "project_owner": "owner", "project_number": "1"}
        result = validate_config(raw)
        self.assertFalse(result.valid)
        self.assertTrue(any("board.project_number" in error for error in result.errors))


    def test_null_project_fields_are_allowed(self):
        raw = load_fixture("config/valid.json")
        raw["board"] = {"tier": "native", "project_owner": None, "project_number": None}
        result = validate_config(raw)
        self.assertTrue(result.valid, result.errors)

    def test_authority_and_tier_must_agree(self):
        native_compatible = load_fixture("config/valid.json")
        native_compatible["board"]["tier"] = "compatible"
        self.assertFalse(validate_config(native_compatible).valid)

        labels_native = load_fixture("config/valid.json")
        labels_native["lifecycle_authority"] = "labels"
        self.assertFalse(validate_config(labels_native).valid)

    def test_duplicate_json_fields_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(
                '{"schema":"devflow.project/v1","schema":"devflow.project/v1"}',
                encoding="utf-8",
            )
            result = load_config(path)
            self.assertFalse(result.valid)
            self.assertTrue(any("duplicate JSON field" in error for error in result.errors))

    def test_require_valid_raises_typed_error(self):
        from devflow.config import require_valid_config

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(json.dumps(load_fixture("config/invalid.json")), encoding="utf-8")
            with self.assertRaises(DevflowError) as ctx:
                require_valid_config(path)
            self.assertEqual(ctx.exception.code, CONFIG_INVALID)


if __name__ == "__main__":
    unittest.main()
