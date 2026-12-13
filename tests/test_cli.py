from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from devflow.cli import main
from tests.support import fixture_text


class CliTests(unittest.TestCase):
    def _run(self, argv):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main(argv)
        return code, output.getvalue()

    def test_config_validate_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(fixture_text("config/valid.json"), encoding="utf-8")
            code, output = self._run(["config", "validate", "--config", str(path), "--json"])
            self.assertEqual(code, 0)
            payload = json.loads(output)
            self.assertTrue(payload["valid"])
            self.assertEqual(payload["effective"]["repository"]["full_name"], "owner/repo")

    def test_invalid_config_exit_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(fixture_text("config/invalid.json"), encoding="utf-8")
            code, output = self._run(["config", "validate", "--config", str(path), "--json"])
            self.assertEqual(code, 2)
            payload = json.loads(output)
            self.assertFalse(payload["valid"])


    def test_invalid_config_type_is_a_config_error_not_internal_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            payload = json.loads(fixture_text("config/valid.json"))
            payload["classification"] = []
            path.write_text(json.dumps(payload), encoding="utf-8")
            code, output = self._run(["config", "validate", "--config", str(path), "--json"])
            self.assertEqual(code, 2)
            parsed = json.loads(output)
            self.assertFalse(parsed["valid"])
            self.assertTrue(parsed["errors"])


    def test_status_invalid_config_is_config_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            payload = json.loads(fixture_text("config/valid.json"))
            payload["classification"] = []
            path.write_text(json.dumps(payload), encoding="utf-8")
            code, output = self._run(["status", "--config", str(path), "--issue", "42", "--json"])
            self.assertEqual(code, 2)
            parsed = json.loads(output)
            self.assertEqual(parsed["error"]["code"], "CONFIG_INVALID")

    def test_missing_config_exit_code(self):
        code, output = self._run(["config", "validate", "--config", "/tmp/no-such-devflow-config.json", "--json"])
        self.assertEqual(code, 2)
        payload = json.loads(output)
        self.assertFalse(payload["valid"])


if __name__ == "__main__":
    unittest.main()
