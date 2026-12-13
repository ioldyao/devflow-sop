from __future__ import annotations

import unittest

from devflow.capabilities import discover_capabilities
from devflow.config import validate_config
from devflow.errors import AUTH_MISSING, NOT_FOUND, DevflowError
from tests.support import load_fixture, make_identity, standard_transport, valid_config


class CapabilityTests(unittest.TestCase):
    def test_all_supported_features(self):
        report = discover_capabilities(standard_transport(), make_identity(), valid_config(), sample_issue=42)
        self.assertEqual(report["features"]["planning_statuses"]["state"], "supported")
        self.assertEqual(report["features"]["issue_types"]["state"], "supported")
        self.assertEqual(report["features"]["issue_fields"]["state"], "supported")
        self.assertEqual(report["features"]["sub_issues"]["state"], "supported")
        self.assertEqual(report["features"]["dependencies"]["state"], "supported")
        self.assertEqual(report["features"]["projects"]["state"], "supported")
        self.assertEqual(report["features"]["repository_board"]["state"], "unknown")
        self.assertTrue(report["board_levels"]["lifecycle_available"])
        self.assertTrue(report["board_levels"]["task_list_available"])
        self.assertEqual(report["board_levels"]["board_available"], "unknown")
        self.assertFalse(report["board_levels"]["board_verified"])

    def test_projects_permission_is_not_a_grant(self):
        transport = standard_transport()
        transport.graphql_routes["projects"] = DevflowError(AUTH_MISSING, "missing read:project", {"status": 403})
        report = discover_capabilities(transport, make_identity(), valid_config(), sample_issue=42)
        self.assertEqual(report["features"]["projects"]["state"], "unauthorized")
        self.assertEqual(report["features"]["projects"]["permission"]["state"], "denied")
        self.assertTrue(any("optional Projects disabled" in warning for warning in report["warnings"]))
        self.assertEqual(report["authority"]["lifecycle"], "native_status")

    def test_planning_status_404_is_unsupported_not_fallback(self):
        transport = standard_transport()
        transport.routes["/repos/owner/repo/planning-statuses"] = DevflowError(NOT_FOUND, "not available", {"status": 404})
        report = discover_capabilities(transport, make_identity(), valid_config(), sample_issue=42)
        self.assertEqual(report["features"]["planning_statuses"]["state"], "unsupported")
        self.assertFalse(report["board_levels"]["lifecycle_available"])
        self.assertTrue(report["authority_mismatch"])
        self.assertEqual(report["authority"]["lifecycle"], "native_status")
        self.assertTrue(any("no automatic switch" in warning for warning in report["warnings"]))


    def test_issue_types_404_is_documented_unsupported(self):
        transport = standard_transport()
        transport.routes["/repos/owner/repo/issue-types"] = DevflowError(NOT_FOUND, "not available", {"status": 404})
        report = discover_capabilities(transport, make_identity(), valid_config(), sample_issue=42)
        self.assertEqual(report["features"]["issue_types"]["state"], "unsupported")

    def test_issue_scoped_404_is_unknown_not_unsupported(self):
        transport = standard_transport()
        transport.routes["/repos/owner/repo/issues/42/sub_issues"] = DevflowError(NOT_FOUND, "not found", {"status": 404})
        report = discover_capabilities(transport, make_identity(), valid_config(), sample_issue=42)
        self.assertEqual(report["features"]["sub_issues"]["state"], "unknown")
        self.assertIn("cannot distinguish", report["features"]["sub_issues"]["evidence"])

    def test_graphql_404_is_unknown(self):
        transport = standard_transport()
        transport.graphql_routes["issue_fields"] = DevflowError(NOT_FOUND, "not found", {"status": 404})
        report = discover_capabilities(transport, make_identity(), valid_config(), sample_issue=42)
        self.assertEqual(report["features"]["issue_fields"]["state"], "unknown")

    def test_no_issue_fields_warns_about_configured_risk_field(self):
        transport = standard_transport()
        transport.graphql_routes["issue_fields"] = {"repository": {"issueFields": {"totalCount": 0}}}
        report = discover_capabilities(transport, make_identity(), valid_config(), sample_issue=42)
        self.assertEqual(report["features"]["issue_fields"]["count"], 0)
        self.assertTrue(any("no issue fields are defined" in warning for warning in report["warnings"]))

    def test_compatible_tier_is_not_a_board(self):
        raw = load_fixture("config/valid.json")
        raw["board"]["tier"] = "compatible"
        raw["lifecycle_authority"] = "labels"
        raw["classification"]["mode"] = "labels"
        raw["classification"]["risk_field"] = None
        config = validate_config(raw)
        report = discover_capabilities(standard_transport(), make_identity(), config, sample_issue=42)
        self.assertFalse(report["board_levels"]["board_available"])
        self.assertTrue(report["board_levels"]["task_list_available"])
        self.assertEqual(report["authority"]["board_tier"], "compatible")
        self.assertTrue(any("not a board layout" in warning for warning in report["warnings"]))

    def test_projects_tier_is_not_verified(self):
        raw = load_fixture("config/valid.json")
        raw["board"]["tier"] = "projects"
        config = validate_config(raw)
        report = discover_capabilities(standard_transport(), make_identity(), config, sample_issue=42)
        self.assertEqual(report["board_levels"]["board_available"], "unknown")
        self.assertFalse(report["board_levels"]["board_verified"])


    def test_truncated_relationship_probe_is_incomplete(self):
        transport = standard_transport()
        from devflow.transport import Paginated

        transport.list_routes["/repos/owner/repo/issues/42/sub_issues"] = Paginated(
            items=load_fixture("github/sub_issues.json"), pages=5, complete=False, truncated=True
        )
        report = discover_capabilities(transport, make_identity(), valid_config(), sample_issue=42)
        self.assertFalse(report["features"]["sub_issues"]["complete"])
        self.assertTrue(any("sub_issues result is incomplete" in warning for warning in report["warnings"]))

    def test_no_sample_issue_leaves_relationships_unknown(self):
        report = discover_capabilities(standard_transport(), make_identity(), valid_config(), sample_issue=None)
        self.assertEqual(report["features"]["sub_issues"]["state"], "unknown")
        self.assertEqual(report["features"]["dependencies"]["state"], "unknown")
        self.assertTrue(any("sub-issues not probed" in warning for warning in report["warnings"]))
        self.assertTrue(any("dependencies not probed" in warning for warning in report["warnings"]))


if __name__ == "__main__":
    unittest.main()
