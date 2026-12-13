from __future__ import annotations

import unittest

from devflow.errors import PARSE_ERROR, DevflowError
from devflow.status import build_status
from devflow.transport import Paginated
from tests.support import (
    confirmed_transport,
    load_fixture,
    make_identity,
    standard_transport,
    valid_config,
)


def review(login, state, commit_id, submitted_at, review_id):
    return {
        "id": review_id,
        "user": {"login": login},
        "state": state,
        "commit_id": commit_id,
        "submitted_at": submitted_at,
    }


class CheckRunsTests(unittest.TestCase):
    def test_later_page_failure_is_not_green(self):
        transport = confirmed_transport()
        success = {"name": "tests", "status": "completed", "conclusion": "success"}
        failure = {"name": "lint", "status": "completed", "conclusion": "failure"}

        def route(params):
            page = int((params or {}).get("page", 1))
            if page == 1:
                return {"total_count": 101, "check_runs": [success] * 100}
            return {"total_count": 101, "check_runs": [failure]}

        transport.routes["/repos/owner/repo/commits/abc123/check-runs"] = route
        report = build_status(transport, make_identity(), valid_config(), 42)
        checks = report["facts"]["prs"][0]["checks"]
        self.assertTrue(checks["complete"])
        self.assertEqual(checks["observed"], 101)
        self.assertEqual(checks["sha"], "abc123")
        self.assertEqual(report["facts"]["ci_green"]["state"], "known")
        self.assertFalse(report["facts"]["ci_green"]["value"])

    def test_truncated_check_run_collection_is_unknown(self):
        transport = confirmed_transport()
        success = {"name": "tests", "status": "completed", "conclusion": "success"}
        transport.routes["/repos/owner/repo/commits/abc123/check-runs"] = lambda params: {
            "total_count": 1000,
            "check_runs": [success] * 100,
        }
        report = build_status(transport, make_identity(), valid_config(), 42)
        checks = report["facts"]["prs"][0]["checks"]
        self.assertFalse(checks["complete"])
        self.assertTrue(checks["truncated"])
        self.assertEqual(report["facts"]["ci_green"]["state"], "unknown")


    def test_short_page_below_total_count_is_not_complete(self):
        transport = confirmed_transport()
        transport.routes["/repos/owner/repo/commits/abc123/check-runs"] = lambda params: {
            "total_count": 5,
            "check_runs": [{"name": "tests", "status": "completed", "conclusion": "success"}],
        }
        report = build_status(transport, make_identity(), valid_config(), 42)
        checks = report["facts"]["prs"][0]["checks"]
        self.assertFalse(checks["complete"])
        self.assertTrue(checks["truncated"])
        self.assertEqual(report["facts"]["ci_green"]["state"], "unknown")

    def test_running_checks_are_pending(self):
        transport = confirmed_transport()
        transport.routes["/repos/owner/repo/commits/abc123/check-runs"] = {
            "total_count": 1,
            "check_runs": [{"name": "tests", "status": "in_progress", "conclusion": None}],
        }
        report = build_status(transport, make_identity(), valid_config(), 42)
        self.assertEqual(report["facts"]["ci_green"]["state"], "pending")

    def test_legacy_commit_status_success_is_observed(self):
        transport = confirmed_transport()
        transport.routes["/repos/owner/repo/commits/abc123/check-runs"] = {"total_count": 0, "check_runs": []}
        transport.routes["/repos/owner/repo/commits/abc123/status"] = load_fixture("github/commit_status.json")
        report = build_status(transport, make_identity(), valid_config(), 42)
        self.assertEqual(report["facts"]["ci_green"]["state"], "known")
        self.assertTrue(report["facts"]["ci_green"]["value"])
        self.assertEqual(report["facts"]["prs"][0]["commit_status"]["state"], "known")


    def test_empty_commit_status_is_none_not_pending(self):
        transport = confirmed_transport()
        transport.routes["/repos/owner/repo/commits/abc123/check-runs"] = {"total_count": 0, "check_runs": []}
        transport.routes["/repos/owner/repo/commits/abc123/status"] = {"state": "pending", "total_count": 0, "statuses": []}
        report = build_status(transport, make_identity(), valid_config(), 42)
        self.assertEqual(report["facts"]["prs"][0]["commit_status"]["state"], "none")
        self.assertEqual(report["facts"]["ci_green"]["state"], "none")


    def test_truncated_commit_status_is_unknown(self):
        transport = confirmed_transport()
        transport.routes["/repos/owner/repo/commits/abc123/check-runs"] = {"total_count": 0, "check_runs": []}
        transport.routes["/repos/owner/repo/commits/abc123/status"] = {
            "state": "success",
            "total_count": 101,
            "statuses": [{"context": "ci", "state": "success"}] * 100,
        }
        report = build_status(transport, make_identity(), valid_config(), 42)
        self.assertEqual(report["facts"]["prs"][0]["commit_status"]["state"], "unknown")
        self.assertEqual(report["facts"]["ci_green"]["state"], "unknown")

    def test_commit_status_failure_is_not_green(self):
        transport = confirmed_transport()
        transport.routes["/repos/owner/repo/commits/abc123/check-runs"] = {"total_count": 0, "check_runs": []}
        transport.routes["/repos/owner/repo/commits/abc123/status"] = {
            "state": "failure",
            "total_count": 1,
            "statuses": [{"context": "ci/legacy", "state": "failure"}],
        }
        report = build_status(transport, make_identity(), valid_config(), 42)
        self.assertFalse(report["facts"]["ci_green"]["value"])

    def test_required_checks_are_not_claimed(self):
        report = build_status(confirmed_transport(), make_identity(), valid_config(), 42)
        self.assertEqual(report["facts"]["required_checks"]["state"], "unknown")


class ReviewHeadTests(unittest.TestCase):
    def _reviews(self, items, complete=True, pages=1):
        transport = confirmed_transport()
        transport.list_routes["/repos/owner/repo/pulls/8/reviews"] = Paginated(
            items=items, pages=pages, complete=complete, truncated=not complete
        )
        return build_status(transport, make_identity(), valid_config(), 42)

    def test_old_sha_approval_is_not_current_approval(self):
        report = self._reviews([review("alice", "APPROVED", "oldsha", "2026-12-12T00:00:00Z", 1)])
        reviews = report["facts"]["prs"][0]["reviews"]
        self.assertFalse(reviews["approved"])
        self.assertEqual(reviews["historical_approvals"], 1)
        self.assertFalse(report["facts"]["review_approval"]["value"])

    def test_current_sha_approval_counts(self):
        report = self._reviews([review("alice", "APPROVED", "abc123", "2026-12-13T00:00:00Z", 1)])
        self.assertTrue(report["facts"]["prs"][0]["reviews"]["approved"])
        self.assertTrue(report["facts"]["review_approval"]["value"])

    def test_later_changes_requested_wins(self):
        report = self._reviews(
            [
                review("alice", "APPROVED", "abc123", "2026-12-13T00:00:00Z", 1),
                review("alice", "CHANGES_REQUESTED", "abc123", "2026-12-13T01:00:00Z", 2),
            ]
        )
        reviews = report["facts"]["prs"][0]["reviews"]
        self.assertFalse(reviews["approved"])
        self.assertEqual(reviews["changes_requested_by"], ["alice"])

    def test_dismissed_approval_does_not_count(self):
        report = self._reviews(
            [
                review("alice", "APPROVED", "abc123", "2026-12-13T00:00:00Z", 1),
                review("alice", "DISMISSED", "abc123", "2026-12-13T01:00:00Z", 2),
            ]
        )
        reviews = report["facts"]["prs"][0]["reviews"]
        self.assertFalse(reviews["approved"])
        self.assertTrue(reviews["dismissed"])

    def test_complete_multipage_reviews_count(self):
        report = self._reviews(
            [review("alice", "APPROVED", "abc123", "2026-12-13T00:00:00Z", 1)],
            complete=True,
            pages=2,
        )
        self.assertTrue(report["facts"]["prs"][0]["reviews"]["complete"])
        self.assertTrue(report["facts"]["review_approval"]["value"])

    def test_incomplete_reviews_are_unknown(self):
        report = self._reviews(
            [review("alice", "APPROVED", "abc123", "2026-12-13T00:00:00Z", 1)],
            complete=False,
            pages=5,
        )
        self.assertEqual(report["facts"]["prs"][0]["reviews"]["state"], "unknown")
        self.assertEqual(report["facts"]["review_approval"]["state"], "unknown")


    def test_old_changes_requested_blocks_new_head_approval(self):
        report = self._reviews(
            [
                review("alice", "CHANGES_REQUESTED", "oldsha", "2026-12-12T00:00:00Z", 1),
                review("bob", "APPROVED", "abc123", "2026-12-13T00:00:00Z", 2),
            ]
        )
        reviews = report["facts"]["prs"][0]["reviews"]
        self.assertEqual(reviews["unresolved_changes_requested_by"], ["alice"])
        self.assertFalse(reviews["approved"])
        self.assertFalse(report["facts"]["review_approval"]["value"])

    def test_same_reviewer_new_head_approval_resolves_old_changes(self):
        report = self._reviews(
            [
                review("alice", "CHANGES_REQUESTED", "oldsha", "2026-12-12T00:00:00Z", 1),
                review("alice", "APPROVED", "abc123", "2026-12-13T00:00:00Z", 2),
            ]
        )
        reviews = report["facts"]["prs"][0]["reviews"]
        self.assertEqual(reviews["unresolved_changes_requested_by"], [])
        self.assertTrue(reviews["approved"])

    def test_dismissed_old_changes_does_not_block_or_approve(self):
        report = self._reviews(
            [
                review("alice", "CHANGES_REQUESTED", "oldsha", "2026-12-12T00:00:00Z", 1),
                review("alice", "DISMISSED", "abc123", "2026-12-13T00:00:00Z", 2),
            ]
        )
        reviews = report["facts"]["prs"][0]["reviews"]
        self.assertEqual(reviews["unresolved_changes_requested_by"], [])
        self.assertEqual(reviews["dismissed_by"], ["alice"])
        self.assertFalse(reviews["approved"])

    def test_native_changes_requested_blocks_exact_head_approval(self):
        transport = confirmed_transport()
        transport.graphql_routes["pull_request_review_decision"] = "CHANGES_REQUESTED"
        transport.list_routes["/repos/owner/repo/pulls/8/reviews"] = Paginated(
            items=[review("alice", "APPROVED", "abc123", "2026-12-13T00:00:00Z", 1)],
            pages=1,
            complete=True,
            truncated=False,
        )
        report = build_status(transport, make_identity(), valid_config(), 42)
        reviews = report["facts"]["prs"][0]["reviews"]
        self.assertEqual(reviews["native_review_decision"]["value"], "CHANGES_REQUESTED")
        self.assertFalse(reviews["approved"])

    def test_native_approved_does_not_validate_old_approval(self):
        transport = confirmed_transport()
        transport.graphql_routes["pull_request_review_decision"] = "APPROVED"
        transport.list_routes["/repos/owner/repo/pulls/8/reviews"] = Paginated(
            items=[review("alice", "APPROVED", "oldsha", "2026-12-12T00:00:00Z", 1)],
            pages=1,
            complete=True,
            truncated=False,
        )
        report = build_status(transport, make_identity(), valid_config(), 42)
        reviews = report["facts"]["prs"][0]["reviews"]
        self.assertEqual(reviews["historical_approvals_by"], ["alice"])
        self.assertFalse(reviews["approved"])

    def test_native_review_decision_unavailable_is_reported(self):
        transport = confirmed_transport()
        transport.graphql_routes["pull_request_review_decision"] = DevflowError(PARSE_ERROR, "review decision unavailable")
        transport.list_routes["/repos/owner/repo/pulls/8/reviews"] = Paginated(
            items=[review("alice", "APPROVED", "abc123", "2026-12-13T00:00:00Z", 1)],
            pages=1,
            complete=True,
            truncated=False,
        )
        report = build_status(transport, make_identity(), valid_config(), 42)
        reviews = report["facts"]["prs"][0]["reviews"]
        self.assertEqual(reviews["native_review_decision"]["state"], "unknown")
        self.assertTrue(reviews["approved"])


    def test_commented_after_changes_requested_does_not_clear_block(self):
        report = self._reviews(
            [
                review("alice", "CHANGES_REQUESTED", "oldsha", "2026-12-12T00:00:00Z", 1),
                review("alice", "COMMENTED", "abc123", "2026-12-13T00:00:00Z", 2),
                review("bob", "APPROVED", "abc123", "2026-12-13T01:00:00Z", 3),
            ]
        )
        reviews = report["facts"]["prs"][0]["reviews"]
        self.assertEqual(reviews["unresolved_changes_requested_by"], ["alice"])
        self.assertIn("alice", reviews["non_decisive_reviews_by"])
        self.assertFalse(reviews["approved"])
        self.assertFalse(report["facts"]["review_approval"]["value"])

    def test_pending_after_changes_requested_does_not_clear_block(self):
        report = self._reviews(
            [
                review("alice", "CHANGES_REQUESTED", "oldsha", "2026-12-12T00:00:00Z", 1),
                review("alice", "PENDING", "abc123", "2026-12-13T00:00:00Z", 2),
            ]
        )
        reviews = report["facts"]["prs"][0]["reviews"]
        self.assertEqual(reviews["unresolved_changes_requested_by"], ["alice"])
        self.assertFalse(reviews["approved"])

    def test_unknown_review_state_is_unknown(self):
        report = self._reviews(
            [review("alice", "MYSTERY_STATE", "abc123", "2026-12-13T00:00:00Z", 1)]
        )
        reviews = report["facts"]["prs"][0]["reviews"]
        self.assertEqual(reviews["state"], "unknown")
        self.assertIsNone(reviews["approved"])
        self.assertEqual(reviews["unknown_review_states_by"], ["alice"])

    def test_reviewer_independence_is_unverified(self):
        report = self._reviews([review("alice", "APPROVED", "abc123", "2026-12-13T00:00:00Z", 1)])
        self.assertEqual(report["facts"]["prs"][0]["reviews"]["reviewer_independence"], "unverified")



class RelationshipPaginationTests(unittest.TestCase):
    def test_truncated_dependencies_are_unknown(self):
        transport = confirmed_transport()
        transport.list_routes["/repos/owner/repo/issues/42/dependencies/blocked_by"] = Paginated(
            items=load_fixture("github/blocked_by.json"), pages=5, complete=False, truncated=True
        )
        report = build_status(transport, make_identity(), valid_config(), 42)
        self.assertEqual(report["issue"]["dependencies"]["state"], "unknown")
        self.assertEqual(report["issue"]["dependencies"]["state_kind"], "incomplete")
        self.assertIn("dependencies", report["signals"]["unknown_facts"])


    def test_truncated_field_values_make_risk_unavailable(self):
        transport = confirmed_transport()
        transport.list_routes["/repos/owner/repo/issues/42/issue-field-values"] = Paginated(
            items=load_fixture("github/issue_field_values.json"), pages=2, complete=False, truncated=True
        )
        report = build_status(transport, make_identity(), valid_config(), 42)
        self.assertEqual(report["issue"]["risk"]["state"], "unavailable")
        self.assertIn("risk", report["signals"]["unknown_facts"])

    def test_truncated_sub_issues_are_unknown(self):
        transport = confirmed_transport()
        transport.list_routes["/repos/owner/repo/issues/42/sub_issues"] = Paginated(
            items=load_fixture("github/sub_issues.json"), pages=5, complete=False, truncated=True
        )
        report = build_status(transport, make_identity(), valid_config(), 42)
        self.assertEqual(report["issue"]["sub_issues"]["state"], "unknown")
        self.assertEqual(report["issue"]["sub_issues"]["state_kind"], "incomplete")
        self.assertIn("sub_issues", report["signals"]["unknown_facts"])


class PrAssociationTests(unittest.TestCase):
    def test_cross_repository_same_number_is_not_fetched_as_local(self):
        transport = standard_transport()
        timeline = load_fixture("github/timeline.json")
        timeline[0]["source"]["issue"]["repository_url"] = "https://api.github.com/repos/other/repo"
        timeline[0]["source"]["issue"]["html_url"] = "https://github.com/other/repo/pull/8"
        transport.list_routes["/repos/owner/repo/issues/42/timeline"] = Paginated(timeline, 1, True, False)
        report = build_status(transport, make_identity(), valid_config(), 42)
        self.assertEqual(report["facts"]["prs"][0]["repository"], "other/repo")
        self.assertFalse(report["facts"]["prs"][0]["supported"])
        self.assertFalse(any(call[1] == "/repos/owner/repo/pulls/8" for call in transport.calls if call[0] == "rest_get"))

    def test_ordinary_reference_is_not_a_pr(self):
        transport = standard_transport()
        timeline = [{"event": "cross-referenced", "source": {"issue": {"number": 1, "pull_request": None}}}]
        transport.list_routes["/repos/owner/repo/issues/42/timeline"] = Paginated(timeline, 1, True, False)
        report = build_status(transport, make_identity(), valid_config(), 42)
        self.assertEqual(report["facts"]["prs"], [])
        self.assertEqual(report["facts"]["association_state"], "known")

    def test_cross_reference_is_ambiguous_until_closing_reference(self):
        report = build_status(standard_transport(), make_identity(), valid_config(), 42)
        self.assertEqual(len(report["facts"]["cross_referenced_prs"]), 1)
        self.assertEqual(report["facts"]["confirmed_delivery_prs"], [])
        self.assertEqual(report["facts"]["cross_referenced_prs"][0]["association"], "cross_reference")

    def test_confirmed_delivery_comes_from_closing_references(self):
        report = build_status(confirmed_transport(), make_identity(), valid_config(), 42)
        self.assertEqual(len(report["facts"]["confirmed_delivery_prs"]), 1)
        self.assertEqual(report["facts"]["confirmed_delivery_prs"][0]["association"], "confirmed_delivery")


    def test_truncated_closing_references_are_not_complete(self):
        transport = standard_transport()
        transport.graphql_routes["issue_closing_prs"] = {
            "nodes": [
                {
                    "number": 8,
                    "url": "https://github.com/owner/repo/pull/8",
                    "repository": {"nameWithOwner": "owner/repo"},
                }
            ],
            "total_count": 21,
            "complete": False,
            "truncated": True,
        }
        report = build_status(transport, make_identity(), valid_config(), 42)
        self.assertEqual(report["facts"]["association_state"], "partial")
        self.assertEqual(report["facts"]["pr_ready"]["state"], "unknown")

    def test_more_than_ten_associations_are_truncated(self):
        transport = standard_transport()
        timeline = []
        for number in range(1, 12):
            timeline.append(
                {
                    "event": "cross-referenced",
                    "source": {
                        "issue": {
                            "number": number,
                            "html_url": "https://github.com/owner/repo/pull/%d" % number,
                            "repository_url": "https://api.github.com/repos/owner/repo",
                            "pull_request": {"url": "https://api.github.com/repos/owner/repo/pulls/%d" % number},
                        }
                    },
                }
            )
        transport.list_routes["/repos/owner/repo/issues/42/timeline"] = Paginated(timeline, 1, True, False)
        report = build_status(transport, make_identity(), valid_config(), 42)
        self.assertTrue(report["facts"]["prs_truncated"])
        self.assertEqual(report["facts"]["association_state"], "partial")
        self.assertEqual(report["facts"]["pr_ready"]["state"], "unknown")


if __name__ == "__main__":
    unittest.main()
