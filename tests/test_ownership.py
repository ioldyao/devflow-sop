from __future__ import annotations

import unittest

from devflow.ownership import owner_status

MANIFEST = {
    "owner": {"actor": "owner", "claimed_at": "2026-12-14T00:00:00Z"},
}
BRANCH = "devflow/4-task"
CHECKPOINT = "a" * 40


def issue(*assignees: str) -> dict:
    return {"assignees": [{"login": login} for login in assignees]}


class OwnershipTests(unittest.TestCase):
    def test_owner_match(self):
        status = owner_status(MANIFEST, issue("owner"), "owner")
        self.assertEqual(status["state"], "OWNER_MATCH")
        self.assertTrue(status["can_continue_without_handoff"])

    def test_unclaimed_manifest(self):
        status = owner_status(None, issue("owner"), "owner")
        self.assertEqual(status["state"], "OWNER_UNCLAIMED")
        self.assertFalse(status["can_continue_without_handoff"])

    def test_non_owner_requires_handoff(self):
        status = owner_status(MANIFEST, issue("owner"), "other")
        self.assertEqual(status["state"], "HANDOFF_REQUIRED")
        self.assertFalse(status["can_continue_without_handoff"])

    def test_accept_pending_persistence_allows_target(self):
        manifest = {
            "owner": {"actor": "owner", "claimed_at": "2026-12-14T00:00:00Z"},
            "handoff": {
                "from_actor": "owner",
                "to_actor": "other",
                "branch": BRANCH,
                "checkpoint_sha": CHECKPOINT,
                "state": "accept_pending_persistence",
                "requested_at": "2026-12-14T00:00:00Z",
            },
        }
        status = owner_status(manifest, issue("other"), "other", branch=BRANCH, checkpoint_sha=CHECKPOINT, handoff_authorized=True)
        self.assertEqual(status["state"], "HANDOFF_PENDING_PERSISTENCE")
        self.assertTrue(status["can_continue_without_handoff"])

    def test_pending_handoff_requires_branch_and_checkpoint_binding(self):
        manifest = {
            "owner": {"actor": "owner", "claimed_at": "2026-12-14T00:00:00Z"},
            "handoff": {
                "from_actor": "owner",
                "to_actor": "other",
                "state": "accept_pending_persistence",
                "requested_at": "2026-12-14T00:00:00Z",
            },
        }
        status = owner_status(
            manifest,
            issue("other"),
            "other",
            branch=BRANCH,
            checkpoint_sha=CHECKPOINT,
            handoff_authorized=True,
        )
        self.assertEqual(status["state"], "HANDOFF_CONFLICT")

    def test_accept_pending_without_authorization_does_not_continue(self):
        manifest = {
            "owner": {"actor": "owner", "claimed_at": "2026-12-14T00:00:00Z"},
            "handoff": {
                "from_actor": "owner",
                "to_actor": "other",
                "branch": BRANCH,
                "checkpoint_sha": CHECKPOINT,
                "state": "accept_pending_persistence",
                "requested_at": "2026-12-14T00:00:00Z",
            },
        }
        status = owner_status(manifest, issue("other"), "other", branch=BRANCH, checkpoint_sha=CHECKPOINT)
        self.assertEqual(status["state"], "HANDOFF_PENDING_PERSISTENCE")
        self.assertFalse(status["can_continue_without_handoff"])

    def test_accept_pending_requires_target_assignee(self):
        manifest = {
            "owner": {"actor": "owner", "claimed_at": "2026-12-14T00:00:00Z"},
            "handoff": {
                "from_actor": "owner",
                "to_actor": "other",
                "branch": BRANCH,
                "checkpoint_sha": CHECKPOINT,
                "state": "accept_pending_persistence",
                "requested_at": "2026-12-14T00:00:00Z",
            },
        }
        status = owner_status(manifest, issue("owner"), "other", branch=BRANCH, checkpoint_sha=CHECKPOINT, handoff_authorized=True)
        self.assertEqual(status["state"], "HANDOFF_CONFLICT")
        self.assertFalse(status["can_continue_without_handoff"])

    def test_historical_handoff_cannot_authorize_current_write(self):
        manifest = {
            "owner": {"actor": "owner", "claimed_at": "2026-12-14T00:00:00Z"},
            "handoff": {
                "from_actor": "owner",
                "to_actor": "other",
                "branch": BRANCH,
                "checkpoint_sha": CHECKPOINT,
                "state": "accept_pending_persistence",
                "requested_at": "2026-12-14T00:00:00Z",
            },
        }
        status = owner_status(
            manifest,
            issue("other"),
            "other",
            branch=BRANCH, checkpoint_sha=CHECKPOINT, handoff_authorized=True,
            manifest_historical=True,
        )
        self.assertEqual(status["state"], "HANDOFF_CONFLICT")

    def test_same_actor_different_agent_handoff_is_allowed_with_authorization(self):
        manifest = {
            "owner": {
                "actor": "owner",
                "agent": "agent-a",
                "session": "session-a",
                "claimed_at": "2026-12-14T00:00:00Z",
            },
            "handoff": {
                "from_actor": "owner",
                "from_agent": "agent-a",
                "to_actor": "owner",
                "to_agent": "agent-b",
                "to_session": "session-b",
                "branch": BRANCH,
                "checkpoint_sha": CHECKPOINT,
                "state": "accept_pending_persistence",
                "requested_at": "2026-12-14T00:00:00Z",
            },
        }
        status = owner_status(
            manifest,
            issue("owner"),
            "owner",
            agent="agent-b",
            session="session-b",
            branch=BRANCH, checkpoint_sha=CHECKPOINT, handoff_authorized=True,
        )
        self.assertEqual(status["state"], "HANDOFF_PENDING_PERSISTENCE")
        self.assertTrue(status["can_continue_without_handoff"])

    def test_pending_session_missing_is_rejected(self):
        manifest = {
            "owner": {"actor": "owner", "claimed_at": "2026-12-14T00:00:00Z"},
            "handoff": {
                "from_actor": "owner",
                "to_actor": "other",
                "to_session": "session-b",
                "branch": BRANCH,
                "checkpoint_sha": CHECKPOINT,
                "state": "accept_pending_persistence",
                "requested_at": "2026-12-14T00:00:00Z",
            },
        }
        status = owner_status(manifest, issue("other"), "other", branch=BRANCH, checkpoint_sha=CHECKPOINT, handoff_authorized=True)
        self.assertEqual(status["state"], "HANDOFF_CONFLICT")

    def test_agent_session_mismatch(self):
        manifest = {
            "owner": {
                "actor": "owner",
                "agent": "agent-a",
                "session": "session-a",
                "claimed_at": "2026-12-14T00:00:00Z",
            }
        }
        status = owner_status(manifest, issue("owner"), "owner", agent="agent-b", session="session-a")
        self.assertEqual(status["state"], "SESSION_CHANGED")
        self.assertFalse(status["can_continue_without_handoff"])

    def test_multiple_assignees_conflict(self):
        status = owner_status(MANIFEST, issue("owner", "other"), "owner")
        self.assertEqual(status["state"], "OWNER_CONFLICT")


if __name__ == "__main__":
    unittest.main()
