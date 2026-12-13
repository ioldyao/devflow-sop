from __future__ import annotations

import unittest

from devflow.errors import PARSE_ERROR, DevflowError
from devflow.status import build_project_status
from devflow.transport import Paginated
from tests.support import load_fixture, make_identity, standard_transport, valid_config


class ProjectStatusTests(unittest.TestCase):
    def test_overview_groups_open_issues_and_prs(self):
        report = build_project_status(standard_transport(), make_identity(), valid_config())
        self.assertEqual([issue["number"] for issue in report["open_issues"]], [42, 43])
        self.assertEqual(report["lifecycle_groups"], {"In progress": 1, "Backlog": 1})
        self.assertEqual(report["classification_counts"]["type_known"], 1)
        self.assertEqual(report["classification_counts"]["type_unknown"], 1)
        self.assertEqual(report["classification_counts"]["risk_not_collected"], 2)
        self.assertEqual(report["unassigned_issue_numbers"], [43])
        self.assertEqual([pr["number"] for pr in report["open_prs"]], [8, 9])
        self.assertEqual(report["signals"]["draft_pr_numbers"], [8])
        self.assertTrue(report["pagination"]["open_issues"]["complete"])
        self.assertTrue(report["pagination"]["open_prs"]["complete"])

    def test_blocker_sample_reports_partial_when_a_probe_fails(self):
        report = build_project_status(standard_transport(), make_identity(), valid_config())
        self.assertEqual(report["blockers"]["state"], "partial")
        self.assertEqual([issue["number"] for issue in report["blockers"]["blocked_issues"]], [42])
        self.assertIn("blockers", report["signals"]["unknowns"])

    def test_blockers_complete_when_all_sampled(self):
        transport = standard_transport()
        transport.routes["/repos/owner/repo/issues/43/dependencies/blocked_by"] = []
        report = build_project_status(transport, make_identity(), valid_config())
        self.assertEqual(report["blockers"]["state"], "complete")
        self.assertNotIn("blockers", report["signals"]["unknowns"])

    def test_incomplete_issue_page_is_reported(self):
        transport = standard_transport()
        transport.list_routes["/repos/owner/repo/issues"] = Paginated(
            items=load_fixture("github/open_issues.json"),
            pages=5,
            complete=False,
            truncated=True,
        )
        report = build_project_status(transport, make_identity(), valid_config())
        self.assertIn("open_issues", report["signals"]["unknowns"])
        self.assertTrue(any("open issue list" in warning for warning in report["warnings"]))

    def test_open_pr_error_is_reported(self):
        transport = standard_transport()
        transport.list_routes["/repos/owner/repo/pulls"] = DevflowError(PARSE_ERROR, "pulls unavailable")
        report = build_project_status(transport, make_identity(), valid_config())
        self.assertIn("open_prs", report["signals"]["unknowns"])
        self.assertEqual(report["open_prs"], [])

    def test_overview_does_not_fetch_full_issue_details(self):
        transport = standard_transport()
        build_project_status(transport, make_identity(), valid_config())
        self.assertFalse(any(call[0] == "rest_get" and call[1] == "/repos/owner/repo/issues/42" for call in transport.calls))


if __name__ == "__main__":
    unittest.main()
