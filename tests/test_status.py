from __future__ import annotations

import unittest

from devflow.errors import NOT_FOUND, PARSE_ERROR, DevflowError
from devflow.status import build_status
from devflow.transport import Paginated
from tests.support import confirmed_transport, load_fixture, make_identity, standard_transport, valid_config


class StatusTests(unittest.TestCase):
    def test_status_separates_facts(self):
        report = build_status(confirmed_transport(), make_identity(), valid_config(), 42)
        self.assertEqual(report["issue"]["lifecycle"]["state"], "In progress")
        self.assertEqual(report["issue"]["risk"]["value"], "Standard")
        self.assertEqual(report["issue"]["dependencies"]["state"], "known")
        self.assertEqual(report["issue"]["sub_issues"]["total"], 2)
        self.assertEqual(report["facts"]["issue_status"], "In progress")
        self.assertTrue(report["facts"]["pr_ready"]["value"])
        self.assertTrue(report["facts"]["ci_green"]["value"])
        self.assertFalse(report["facts"]["pr_merged"]["value"])
        self.assertTrue(report["facts"]["review_approval"]["value"])
        self.assertEqual(report["facts"]["validation_evidence"]["state"], "not_evaluated")
        self.assertEqual(report["facts"]["required_checks"]["state"], "unknown")
        self.assertEqual(report["signals"]["unknown_facts"], [])

    def test_cross_reference_only_is_not_confirmed_delivery(self):
        report = build_status(standard_transport(), make_identity(), valid_config(), 42)
        self.assertEqual(report["facts"]["association_state"], "known")
        self.assertEqual(report["facts"]["confirmed_delivery_prs"], [])
        self.assertEqual(len(report["facts"]["cross_referenced_prs"]), 1)
        self.assertEqual(report["facts"]["pr_ready"]["state"], "none")
        self.assertEqual(report["facts"]["ci_green"]["state"], "none")
        self.assertEqual(report["facts"]["review_approval"]["state"], "none")

    def test_no_checks_is_not_green(self):
        transport = confirmed_transport()
        transport.routes["/repos/owner/repo/commits/abc123/check-runs"] = {"total_count": 0, "check_runs": []}
        transport.routes["/repos/owner/repo/commits/abc123/status"] = {"state": "none", "total_count": 0, "statuses": []}
        report = build_status(transport, make_identity(), valid_config(), 42)
        self.assertEqual(report["facts"]["ci_green"]["state"], "none")
        self.assertIsNone(report["facts"]["ci_green"]["value"])
        self.assertNotIn("ci_green", report["signals"]["unknown_facts"])

    def test_failed_checks_are_not_green(self):
        transport = confirmed_transport()
        transport.routes["/repos/owner/repo/commits/abc123/check-runs"] = {
            "total_count": 1,
            "check_runs": [{"name": "tests", "status": "completed", "conclusion": "failure"}],
        }
        report = build_status(transport, make_identity(), valid_config(), 42)
        self.assertEqual(report["facts"]["ci_green"]["state"], "known")
        self.assertFalse(report["facts"]["ci_green"]["value"])

    def test_timeline_error_makes_pr_facts_unknown(self):
        transport = confirmed_transport()
        transport.list_routes["/repos/owner/repo/issues/42/timeline"] = DevflowError(PARSE_ERROR, "timeline unavailable")
        report = build_status(transport, make_identity(), valid_config(), 42)
        self.assertEqual(report["facts"]["pr_ready"]["state"], "unknown")
        self.assertEqual(report["facts"]["pr_merged"]["state"], "unknown")
        self.assertEqual(report["facts"]["review_approval"]["state"], "unknown")
        self.assertIn("pr_association", report["signals"]["unknown_facts"])

    def test_dependency_error_is_reported_as_unknown(self):
        transport = standard_transport()
        transport.routes["/repos/owner/repo/issues/42/dependencies/blocked_by"] = DevflowError(PARSE_ERROR, "dependencies unavailable")
        report = build_status(transport, make_identity(), valid_config(), 42)
        self.assertEqual(report["issue"]["dependencies"]["state"], "unknown")
        self.assertIn("dependencies", report["signals"]["unknown_facts"])

    def test_issue_missing_raises(self):
        transport = standard_transport()
        transport.routes.pop("/repos/owner/repo/issues/42")
        with self.assertRaises(DevflowError) as ctx:
            build_status(transport, make_identity(), valid_config(), 42)
        self.assertEqual(ctx.exception.code, NOT_FOUND)

    def test_issue_done_is_not_acceptance(self):
        issue = load_fixture("github/issue.json")
        issue["status"] = {"name": "Done", "category": "completed"}
        transport = standard_transport()
        transport.routes["/repos/owner/repo/issues/42"] = issue
        report = build_status(transport, make_identity(), valid_config(), 42)
        self.assertEqual(report["facts"]["issue_status"], "Done")
        self.assertEqual(report["facts"]["validation_evidence"]["state"], "not_evaluated")

    def test_timeline_truncation_is_unknown(self):
        transport = confirmed_transport()
        transport.list_routes["/repos/owner/repo/issues/42/timeline"] = Paginated(
            items=load_fixture("github/timeline.json"), pages=5, complete=False, truncated=True
        )
        report = build_status(transport, make_identity(), valid_config(), 42)
        self.assertFalse(report["facts"]["timeline_complete"])
        self.assertEqual(report["facts"]["pr_ready"]["state"], "unknown")


if __name__ == "__main__":
    unittest.main()
