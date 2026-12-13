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
