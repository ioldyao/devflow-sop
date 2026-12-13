from __future__ import annotations

import json
import unittest

from devflow.errors import DevflowError, IDENTITY_MISMATCH, PATH_INVALID, SCHEMA_INVALID, SENSITIVE_CONTENT
from devflow.manifest import validate_manifest_text

SHA = "0123456789abcdef0123456789abcdef01234567"
IDENTITY = {
    "repository_id": "R_kgDOExample",
    "repository_full_name": "owner/repo",
    "issue_number": 4,
    "issue_node_id": "I_kwDOExample",
}


def manifest() -> dict:
    return {
        "schema": "devflow.task-manifest/v1",
        "task": {
            "repository_id": IDENTITY["repository_id"],
            "repository_full_name": IDENTITY["repository_full_name"],
            "issue_number": IDENTITY["issue_number"],
            "issue_node_id": IDENTITY["issue_node_id"],
        },
        "owner": {"actor": "owner", "claimed_at": "2026-12-14T00:00:00Z"},
        "checkpoint": {
            "branch": "devflow/4-test",
            "base": "main",
            "recorded_sha": SHA,
            "verified_at": "2026-12-14T00:00:00Z",
        },
    }


class ManifestTests(unittest.TestCase):
    def test_valid_manifest_matches_identity(self):
        data, report = validate_manifest_text(json.dumps(manifest()), expected_identity=IDENTITY)
        self.assertEqual(data["schema"], "devflow.task-manifest/v1")
        self.assertTrue(report["identity"]["repository_match"])

    def test_incomplete_recovery_is_valid_but_not_recoverable(self):
        value = manifest()
        value["recovery"] = {"completed": []}
        _, report = validate_manifest_text(json.dumps(value))
        self.assertEqual(report["recovery_state"], "incomplete")
        self.assertEqual(report["recovery_missing"], ["blockers", "next", "remaining"])

    def test_duplicate_json_key_rejected(self):
        raw = json.dumps(manifest()).replace('"schema": "devflow.task-manifest/v1"', '"schema": "bad", "schema": "devflow.task-manifest/v1"')
        with self.assertRaises(DevflowError) as caught:
            validate_manifest_text(raw)
        self.assertEqual(caught.exception.code, SCHEMA_INVALID)

    def test_wrong_identity_rejected(self):
        with self.assertRaises(DevflowError) as caught:
            validate_manifest_text(json.dumps(manifest()), expected_identity={**IDENTITY, "issue_number": 5})
        self.assertEqual(caught.exception.code, IDENTITY_MISMATCH)

    def test_traversal_document_path_rejected(self):
        value = manifest()
        value["documents"] = {"plan": {"path": "../plan.md", "sha": SHA}}
        with self.assertRaises(DevflowError) as caught:
            validate_manifest_text(json.dumps(value))
        self.assertEqual(caught.exception.code, PATH_INVALID)

    def test_sensitive_token_rejected_without_echoing_secret(self):
        value = manifest()
        value["extensions"] = {"note": "token=ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ012345"}
        with self.assertRaises(DevflowError) as caught:
            validate_manifest_text(json.dumps(value))
        self.assertEqual(caught.exception.code, SENSITIVE_CONTENT)
        self.assertNotIn("ghp_", str(caught.exception.to_dict()))

    def test_empty_documents_object_rejected(self):
        value = manifest()
        value["documents"] = {}
        with self.assertRaises(DevflowError) as caught:
            validate_manifest_text(json.dumps(value))
        self.assertEqual(caught.exception.code, SCHEMA_INVALID)

    def test_numeric_repository_id_rejected(self):
        value = manifest()
        value["task"]["repository_id"] = 123456
        with self.assertRaises(DevflowError) as caught:
            validate_manifest_text(json.dumps(value))
        self.assertEqual(caught.exception.code, SCHEMA_INVALID)

    def test_handoff_same_actor_different_agent_is_allowed(self):
        value = manifest()
        value["handoff"] = {
            "from_actor": "owner",
            "from_agent": "agent-a",
            "to_actor": "owner",
            "to_agent": "agent-b",
            "state": "offered",
            "requested_at": "2026-12-14T00:00:00Z",
        }
        _, report = validate_manifest_text(json.dumps(value))
        self.assertTrue(report["ok"])

    def test_extensions_cannot_carry_live_state(self):
        value = manifest()
        value["extensions"] = {"metadata": {"status": "In progress"}}
        with self.assertRaises(DevflowError) as caught:
            validate_manifest_text(json.dumps(value))
        self.assertEqual(caught.exception.code, "LIVE_STATE_DUPLICATION")

    def test_impossible_timestamp_is_rejected(self):
        value = manifest()
        value["owner"]["claimed_at"] = "2026-02-30T00:00:00Z"
        with self.assertRaises(DevflowError) as caught:
            validate_manifest_text(json.dumps(value))
        self.assertEqual(caught.exception.code, SCHEMA_INVALID)

    def test_excessive_nesting_is_rejected_without_internal_error(self):
        raw = json.dumps(manifest())[:-1] + ',"extensions":{"deep":' + "[" * 20000 + "]" * 20000 + "}}"
        with self.assertRaises(DevflowError) as caught:
            validate_manifest_text(raw)
        self.assertEqual(caught.exception.code, SCHEMA_INVALID)

    def test_handoff_branch_and_checkpoint_are_validated(self):
        value = manifest()
        value["handoff"] = {
            "from_actor": "owner",
            "to_actor": "other",
            "state": "offered",
            "requested_at": "2026-12-14T00:00:00Z",
            "branch": "../escape",
            "checkpoint_sha": SHA,
        }
        with self.assertRaises(DevflowError) as caught:
            validate_manifest_text(json.dumps(value))
        self.assertEqual(caught.exception.code, SCHEMA_INVALID)


if __name__ == "__main__":
    unittest.main()
