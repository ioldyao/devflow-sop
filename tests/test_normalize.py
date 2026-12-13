from __future__ import annotations

import unittest

from devflow.config import validate_config
from devflow.errors import PARSE_ERROR, DevflowError
from devflow.normalize import (
    normalize_dependencies,
    normalize_issue,
    normalize_lifecycle,
    normalize_milestone,
    normalize_risk,
    normalize_sub_issues,
)
from tests.support import load_fixture, valid_config


def labels_config():
    raw = load_fixture("config/valid.json")
    raw["classification"]["mode"] = "labels"
    raw["classification"]["risk_field"] = None
    result = validate_config(raw)
    result.path = "labels"
    return result


class LifecycleTests(unittest.TestCase):
    def test_native_status(self):
        issue = load_fixture("github/issue.json")
        result = normalize_lifecycle(issue, "native_status")
        self.assertEqual(result["state"], "In progress")
        self.assertEqual(result["category"], "started")
        self.assertEqual(result["state_kind"], "known")

    def test_missing_native_status_is_unknown(self):
        issue = load_fixture("github/issue.json")
        issue["status"] = None
        result = normalize_lifecycle(issue, "native_status")
        self.assertEqual(result["state"], "unknown")
        self.assertEqual(result["state_kind"], "unknown")

    def test_labels_conflict(self):
        issue = load_fixture("github/issue.json")
        issue["labels"] = [{"name": "devflow:status/done"}, {"name": "devflow:status/in-progress"}]
        result = normalize_lifecycle(issue, "labels")
        self.assertEqual(result["state"], "unknown")
        self.assertEqual(result["state_kind"], "conflict")
        self.assertTrue(result["conflicts"])


    def test_closed_issue_with_open_label_is_drift(self):
        issue = load_fixture("github/issue.json")
        issue["state"] = "closed"
        issue["labels"] = [{"name": "devflow:status/in-progress"}]
        result = normalize_lifecycle(issue, "labels")
        self.assertEqual(result["state_kind"], "drift")
        self.assertTrue(result["drift"])
        self.assertEqual(result["state"], "In progress")

    def test_open_issue_with_terminal_label_is_drift(self):
        issue = load_fixture("github/issue.json")
        issue["state"] = "open"
        issue["labels"] = [{"name": "devflow:status/done"}]
        result = normalize_lifecycle(issue, "labels")
        self.assertEqual(result["state_kind"], "drift")
        self.assertTrue(any("terminal" in item for item in result["drift"]))

    def test_closed_issue_with_terminal_label_is_consistent(self):
        issue = load_fixture("github/issue.json")
        issue["state"] = "closed"
        issue["labels"] = [{"name": "devflow:status/done"}]
        result = normalize_lifecycle(issue, "labels")
        self.assertEqual(result["state_kind"], "known")
        self.assertEqual(result["drift"], [])

    def test_open_issue_with_open_label_is_consistent(self):
        issue = load_fixture("github/issue.json")
        issue["state"] = "open"
        issue["labels"] = [{"name": "devflow:status/in-progress"}]
        result = normalize_lifecycle(issue, "labels")
        self.assertEqual(result["state_kind"], "known")
        self.assertEqual(result["drift"], [])

    def test_native_authority_ignores_labels(self):
        issue = load_fixture("github/issue.json")
        issue["labels"] = [{"name": "devflow:status/done"}]
        result = normalize_lifecycle(issue, "native_status")
        self.assertEqual(result["state"], "In progress")
        self.assertTrue(any("ignored" in warning for warning in result["warnings"]))


class RiskTests(unittest.TestCase):
    def test_native_field_is_used(self):
        issue = load_fixture("github/issue.json")
        result = normalize_risk(valid_config(), issue, load_fixture("github/issue_field_values.json"))
        self.assertEqual(result["value"], "Standard")
        self.assertEqual(result["state"], "known")

    def test_native_mode_does_not_fallback_to_labels(self):
        issue = load_fixture("github/issue.json")
        issue["labels"] = [{"name": "devflow:risk/high"}]
        result = normalize_risk(valid_config(), issue, [])
        self.assertEqual(result["state"], "unknown")
        self.assertIsNone(result["value"])

    def test_native_field_error_is_unavailable(self):
        issue = load_fixture("github/issue.json")
        result = normalize_risk(valid_config(), issue, None, DevflowError(PARSE_ERROR, "field read failed"))
        self.assertEqual(result["state"], "unavailable")

    def test_labels_mode_uses_labels_and_ignores_field(self):
        issue = load_fixture("github/issue.json")
        issue["labels"] = [{"name": "devflow:risk/high"}]
        result = normalize_risk(labels_config(), issue, load_fixture("github/issue_field_values.json"))
        self.assertEqual(result["value"], "High-risk")
        self.assertEqual(result["mode"], "labels")


    def test_configured_option_values_map_to_canonical_semantics(self):
        raw = load_fixture("config/valid.json")
        raw["classification"]["risk_options"] = {
            "lightweight": "Low",
            "standard": "Medium",
            "high": "Severe",
        }
        config = validate_config(raw)
        issue = load_fixture("github/issue.json")
        values = [{"issue_field_name": "Risk", "value": "Medium", "single_select_option": {"name": "Medium"}}]
        result = normalize_risk(config, issue, values)
        self.assertEqual(result["state"], "known")
        self.assertEqual(result["value"], "Standard")
        self.assertEqual(result["raw_value"], "Medium")

    def test_unexpected_native_value_is_unknown(self):
        issue = load_fixture("github/issue.json")
        values = [{"issue_field_name": "Risk", "value": "Critical", "single_select_option": {"name": "Critical"}}]
        result = normalize_risk(valid_config(), issue, values)
        self.assertEqual(result["state"], "unknown")
        self.assertIsNone(result["value"])
        self.assertEqual(result["raw_value"], "Critical")

    def test_conflicting_native_values_are_not_known(self):
        issue = load_fixture("github/issue.json")
        values = [
            {"issue_field_name": "Risk", "value": "Standard", "single_select_option": {"name": "Standard"}},
            {"issue_field_name": "Risk", "value": "High-risk", "single_select_option": {"name": "High-risk"}},
        ]
        result = normalize_risk(valid_config(), issue, values)
        self.assertEqual(result["state"], "conflict")
        self.assertIsNone(result["value"])

    def test_unknown_risk_label_is_unknown(self):
        issue = load_fixture("github/issue.json")
        issue["labels"] = [{"name": "devflow:risk/unknown"}]
        result = normalize_risk(labels_config(), issue, [])
        self.assertEqual(result["state"], "unknown")
        self.assertEqual(result["raw_value"], "devflow:risk/unknown")

    def test_labels_mode_conflict(self):
        issue = load_fixture("github/issue.json")
        issue["labels"] = [{"name": "devflow:risk/high"}, {"name": "devflow:risk/standard"}]
        result = normalize_risk(labels_config(), issue, [])
        self.assertEqual(result["state"], "conflict")


class RelationshipTests(unittest.TestCase):
    def test_dependency_error_is_unknown_not_empty(self):
        result = normalize_dependencies(None, None, DevflowError(PARSE_ERROR, "dependency read failed"))
        self.assertEqual(result["state"], "unknown")
        self.assertEqual(result["blocked_by"], [])
        self.assertEqual(result["state_kind"], "unavailable")

    def test_confirmed_empty_dependencies_are_known(self):
        result = normalize_dependencies([], [], None)
        self.assertEqual(result["state"], "known")
        self.assertEqual(result["blocked_by"], [])

    def test_sub_issue_error_is_unknown_not_zero(self):
        result = normalize_sub_issues(None, DevflowError(PARSE_ERROR, "sub-issue read failed"))
        self.assertEqual(result["state"], "unknown")
        self.assertIsNone(result["total"])

    def test_confirmed_empty_sub_issues_are_known(self):
        result = normalize_sub_issues([], None)
        self.assertEqual(result["state"], "known")
        self.assertEqual(result["total"], 0)


class IssueNormalizationTests(unittest.TestCase):
    def test_unknown_facts_distinguish_unavailable_from_empty(self):
        issue = load_fixture("github/issue.json")
        error = DevflowError(PARSE_ERROR, "unavailable")
        result = normalize_issue(issue, valid_config(), dependencies_error=error, sub_issues_error=error)
        self.assertIn("dependencies", result["unknown_facts"])
        self.assertIn("sub_issues", result["unknown_facts"])
        self.assertEqual(result["dependencies"]["state"], "unknown")
        self.assertEqual(result["sub_issues"]["state"], "unknown")

    def test_empty_relationships_are_not_unknown(self):
        issue = load_fixture("github/issue.json")
        result = normalize_issue(
            issue,
            valid_config(),
            field_values=load_fixture("github/issue_field_values.json"),
            blocked_by=[],
            blocking=[],
            sub_issues=[],
        )
        self.assertNotIn("dependencies", result["unknown_facts"])
        self.assertNotIn("sub_issues", result["unknown_facts"])
        self.assertEqual(result["dependencies"]["state"], "known")
        self.assertEqual(result["sub_issues"]["total"], 0)

    def test_milestone_none_and_missing_are_distinct(self):
        issue = load_fixture("github/issue.json")
        self.assertEqual(normalize_milestone(issue)["state"], "none")
        del issue["milestone"]
        self.assertEqual(normalize_milestone(issue)["state"], "unknown")

    def test_missing_type_is_unknown(self):
        issue = load_fixture("github/issue.json")
        issue["issue_type"] = None
        result = normalize_issue(issue, valid_config())
        self.assertEqual(result["type"]["state"], "unknown")
        self.assertIn("type", result["unknown_facts"])


if __name__ == "__main__":
    unittest.main()
