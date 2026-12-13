from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from devflow.identity import discover_remotes
from devflow.redact import redact_text, sanitize_remote_url
from devflow.transport import _graphql_error, classify_failure


class RedactionTests(unittest.TestCase):
    def test_https_userinfo_is_removed(self):
        safe = sanitize_remote_url("https://user:secret@github.com/owner/repo.git")
        self.assertEqual(safe, "https://github.com/owner/repo.git")
        self.assertNotIn("secret", safe)

    def test_token_userinfo_is_removed(self):
        safe = sanitize_remote_url("https://x-access-token:ghp_supersecret@github.com/owner/repo.git")
        self.assertNotIn("ghp_", safe)
        self.assertNotIn("supersecret", safe)

    def test_scp_credential_userinfo_is_removed(self):
        safe = sanitize_remote_url("token@github.com:owner/repo.git")
        self.assertEqual(safe, "github.com:owner/repo.git")

    def test_conventional_git_ssh_user_is_preserved(self):
        safe = sanitize_remote_url("git@github.com:owner/repo.git")
        self.assertEqual(safe, "git@github.com:owner/repo.git")

    def test_redact_text(self):
        text = "Authorization: Bearer ghp_supersecret token=abc https://user:secret@github.com/owner/repo"
        safe = redact_text(text)
        self.assertNotIn("supersecret", safe)
        self.assertNotIn("secret@", safe)
        self.assertNotIn("token=abc", safe)

    def test_discover_remotes_does_not_expose_credentials(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "-C", tmp, "init", "-q"], check=True)
            subprocess.run(
                [
                    "git",
                    "-C",
                    tmp,
                    "remote",
                    "add",
                    "origin",
                    "https://user:secret@github.com/owner/repo.git",
                ],
                check=True,
            )
            remotes = discover_remotes(tmp)
            self.assertEqual(len(remotes), 1)
            payload = json.dumps(remotes[0].to_dict())
            self.assertNotIn("secret", payload)
            self.assertNotIn("user:", payload)
            self.assertTrue(remotes[0].url_redacted)

    def test_graphql_error_message_is_redacted(self):
        error = _graphql_error([{"type": "X", "message": "token=ghp_supersecret https://user:secret@github.com/owner/repo"}])
        payload = json.dumps(error.to_dict())
        self.assertNotIn("supersecret", payload)
        self.assertNotIn("secret@", payload)


    def test_bearer_and_basic_headers_are_fully_redacted(self):
        for header in (
            "Authorization: Bearer ghp_supersecret",
            "Authorization: Basic dXNlcjpwYXNzd29yZA==",
            "Proxy-Authorization: Bearer abcdef",
        ):
            safe = redact_text(header)
            self.assertIn("[redacted]", safe)
            self.assertNotIn("ghp_", safe)
            self.assertNotIn("dXNlcjpwYXNzd29yZA", safe)
            self.assertNotIn("abcdef", safe)

    def test_auth_header_is_redacted_before_truncation(self):
        text = "Authorization: Basic " + ("A" * 400) + " supersecret"
        error = classify_failure(text, "", 1)
        payload = json.dumps(error.to_dict())
        self.assertNotIn("supersecret", payload)
        self.assertNotIn("A" * 50, payload)
        self.assertNotIn("detail", error.detail)
        self.assertNotIn("redacted_detail", error.detail)

    def test_failure_detail_does_not_expose_credentials(self):
        error = classify_failure(
            "HTTP 500 Authorization: Bearer ghp_supersecret https://user:secret@github.com/owner/repo",
            "",
            1,
        )
        payload = json.dumps(error.to_dict())
        self.assertNotIn("supersecret", payload)
        self.assertNotIn("secret@", payload)


if __name__ == "__main__":
    unittest.main()
