from __future__ import annotations

import unittest

from devflow.errors import IDENTITY_MISMATCH
from devflow.identity import GitRemote, parse_remote_url, resolve_identity, resolve_target
from tests.support import load_fixture, make_identity, standard_transport, valid_config


class RemoteParsingTests(unittest.TestCase):
    def test_parse_https(self):
        self.assertEqual(parse_remote_url("https://github.com/owner/repo.git"), ("github.com", "owner", "repo"))

    def test_parse_ssh(self):
        self.assertEqual(parse_remote_url("git@github.com:owner/repo.git"), ("github.com", "owner", "repo"))
        self.assertEqual(parse_remote_url("ssh://git@github.com/owner/repo.git"), ("github.com", "owner", "repo"))

    def test_parse_non_github(self):
        host, owner, repo = parse_remote_url("https://gitlab.com/owner/repo.git")
        self.assertEqual((host, owner, repo), ("gitlab.com", "owner", "repo"))

    def test_parse_unparseable(self):
        self.assertEqual(parse_remote_url("not-a-url"), (None, None, None))


class TargetTests(unittest.TestCase):
    def test_config_target(self):
        target = resolve_target(valid_config())
        self.assertEqual(target.full_name, "owner/repo")
        self.assertEqual(target.repository_id, "R_test")
        self.assertEqual(target.source, "config")

    def test_explicit_target_wins(self):
        target = resolve_target(valid_config(), "other/project")
        self.assertEqual(target.full_name, "other/project")
        self.assertEqual(target.source, "explicit")


class IdentityTests(unittest.TestCase):
    def test_config_identity_validates_node_id(self):
        transport = standard_transport()
        transport.graphql_routes = {
            "node(": {
                "node": {
                    "id": "R_test",
                    "databaseId": 1494288900,
                    "nameWithOwner": "owner/repo",
                    "visibility": "public",
                    "hasIssuesEnabled": True,
                    "defaultBranchRef": {"name": "main"},
                }
            }
        }
        identity = resolve_identity(transport, valid_config(), remotes=[])
        self.assertEqual(identity.repository["id"], "R_test")
        self.assertEqual(identity.repository["database_id"], 1494288900)
        self.assertEqual(identity.repository["full_name"], "owner/repo")

    def test_id_mismatch_fails(self):
        transport = standard_transport()
        transport.graphql_routes = {
            "node(": {
                "node": {
                    "id": "R_other",
                    "databaseId": 1,
                    "nameWithOwner": "owner/repo",
                    "visibility": "public",
                    "hasIssuesEnabled": True,
                    "defaultBranchRef": {"name": "main"},
                }
            }
        }
        with self.assertRaises(Exception) as ctx:
            resolve_identity(transport, valid_config(), remotes=[])
        self.assertEqual(getattr(ctx.exception, "code", None), IDENTITY_MISMATCH)

    def test_rename_is_reported(self):
        transport = standard_transport()
        transport.graphql_routes = {
            "node(": {
                "node": {
                    "id": "R_test",
                    "databaseId": 1494288900,
                    "nameWithOwner": "owner/renamed",
                    "visibility": "public",
                    "hasIssuesEnabled": True,
                    "defaultBranchRef": {"name": "main"},
                }
            }
        }
        identity = resolve_identity(transport, valid_config(), remotes=[])
        self.assertTrue(any("full name changed" in warning for warning in identity.warnings))

    def test_fork_detection(self):
        remotes = [
            GitRemote("origin", "git@github.com:fork/repo.git", "github.com", "fork", "repo", is_origin=True),
            GitRemote("upstream", "git@github.com:owner/repo.git", "github.com", "owner", "repo", is_upstream=True),
        ]
        transport = standard_transport()
        transport.graphql_routes = {
            "node(": {
                "node": {
                    "id": "R_test",
                    "databaseId": 1494288900,
                    "nameWithOwner": "owner/repo",
                    "visibility": "public",
                    "hasIssuesEnabled": True,
                    "defaultBranchRef": {"name": "main"},
                }
            }
        }
        identity = resolve_identity(transport, valid_config(), remotes=remotes)
        self.assertTrue(identity.fork)
        self.assertEqual(identity.origin.full_name, "fork/repo")
        self.assertEqual(identity.upstream.full_name, "owner/repo")

    def test_identity_view_helper(self):
        identity = make_identity()
        self.assertEqual(identity.repository["full_name"], "owner/repo")


if __name__ == "__main__":
    unittest.main()
