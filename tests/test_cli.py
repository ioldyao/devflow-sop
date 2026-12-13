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

    def test_missing_config_exit_code(self):
        code, output = self._run(["config", "validate", "--config", "/tmp/no-such-devflow-config.json", "--json"])
        self.assertEqual(code, 2)
        payload = json.loads(output)
        self.assertFalse(payload["valid"])


if __name__ == "__main__":
    unittest.main()
