from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from devflow.cli import main
from tests.test_manifest import IDENTITY, manifest


class ManifestCliTests(unittest.TestCase):
    def test_manifest_validation_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "manifest.json"
            path.write_text(json.dumps(manifest()), encoding="utf-8")
            identity = Path(tmp) / "identity.json"
            identity.write_text(json.dumps(IDENTITY), encoding="utf-8")

            import contextlib
            import io

            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                code = main(["manifest", "validate", str(path), "--identity-json", str(identity), "--json"])
            self.assertEqual(code, 0)
            report = json.loads(buffer.getvalue())
            self.assertTrue(report["ok"])
            self.assertEqual(report["manifest_path"], str(path))

    def test_manifest_validation_error_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text("{}", encoding="utf-8")
            import contextlib
            import io

            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                code = main(["manifest", "validate", str(path), "--json"])
            self.assertEqual(code, 3)
            report = json.loads(buffer.getvalue())
            self.assertFalse(report["ok"])


if __name__ == "__main__":
    unittest.main()
