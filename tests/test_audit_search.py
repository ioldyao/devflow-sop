from __future__ import annotations

import unittest

from devflow.audit import build_audit, duplicate_candidates
from devflow.errors import PARSE_ERROR, DevflowError
from tests.support import load_fixture, make_identity, standard_transport, valid_config


class MultilingualSearchTests(unittest.TestCase):
    def _issue(self):
        issue = load_fixture("github/issue.json")
        issue["title"] = "任务生命周期与状态查询"
        return issue

    def test_ascii_title_without_terms_reports_not_run(self):
        transport = standard_transport()
        result = duplicate_candidates(transport, "owner/repo", self._issue())
        self.assertEqual(result["state"], "not_run")
        self.assertIsNone(result["query"])

    def test_skill_terms_are_used(self):
        transport = standard_transport()
        result = duplicate_candidates(
            transport,
            "owner/repo",
            self._issue(),
            search_terms=["生命周期", "状态"],
        )
        self.assertEqual(result["state"], "known")
        self.assertEqual(result["query_source"], "skill_terms")
        self.assertIn("生命周期", result["query"])

    def test_no_candidates_is_distinct(self):
        transport = standard_transport()
        transport.routes["/search/issues"] = {"total_count": 0, "incomplete_results": False, "items": []}
        result = duplicate_candidates(transport, "owner/repo", self._issue(), search_terms=["状态"])
        self.assertEqual(result["state"], "no_candidates")
        self.assertEqual(result["items"], [])

    def test_incomplete_results_is_distinct(self):
        transport = standard_transport()
        transport.routes["/search/issues"] = {
            "total_count": 1,
            "incomplete_results": True,
            "items": [{"number": 7, "title": "Candidate", "state": "open", "html_url": "u"}],
        }
        result = duplicate_candidates(transport, "owner/repo", self._issue(), search_terms=["状态"])
        self.assertEqual(result["state"], "incomplete")
        self.assertTrue(result["incomplete_results"])

    def test_search_failure_is_unknown(self):
        transport = standard_transport()
        transport.routes["/search/issues"] = DevflowError(PARSE_ERROR, "search failed")
        result = duplicate_candidates(transport, "owner/repo", self._issue(), search_terms=["状态"])
        self.assertEqual(result["state"], "unknown")

    def test_audit_passes_skill_terms(self):
        transport = standard_transport()
        transport.routes["/repos/owner/repo/issues/42"] = self._issue()
        report = build_audit(
            transport,
            make_identity(),
            valid_config(),
            42,
            search_terms=["生命周期"],
        )
        duplicates = report["readiness_evidence"]["duplicate_candidates"]
        self.assertEqual(duplicates["query_source"], "skill_terms")
        self.assertIn("生命周期", duplicates["query"])


if __name__ == "__main__":
    unittest.main()
