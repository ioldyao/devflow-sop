"""B1-B10 regression tests for Slice B write safety.

These tests are intentionally written against the expected contract, not the
current implementation, so they reproduce the review findings before the fix.
"""

from __future__ import annotations

import unittest
from typing import Any

from devflow.config import validate_config
from devflow.errors import (
    CAPABILITY_MISSING,
    CONFLICT,
    PERMISSION_UNKNOWN,
    POLICY_REFUSED,
    DevflowError,
)
from devflow.issues import CreateRequest, UpdateRequest, create_issue, update_issue
from devflow.labels import ensure_labels, preview_labels
from devflow.lifecycle import label_catalog, replace_snapshot
from devflow.transport import AuthEvidence
from tests.stateful import BODY, LIFECYCLE_LABEL_NAMES, StatefulTransport


def config(lifecycle: str = "native_status", mode: str = "native_fields", tier: str = "native"):
    raw = {
        "schema": "devflow.project/v1",
        "repository": {
            "id": "R_test",
            "full_name": "owner/repo",
            "integration_branch": "main",
        },
        "lifecycle_authority": lifecycle,
        "classification": {
            "mode": mode,
            "risk_field": "Risk",
            "risk_options": {
                "lightweight": "Lightweight",
                "standard": "Standard",
                "high": "High-risk",
            },
        },
        "board": {"tier": tier},
    }
    result = validate_config(raw)
    if not result.valid:
        raise AssertionError(result.errors)
    return result


def update(transport: StatefulTransport, cfg=None, **overrides):
    values = {"issue_number": 42, "authorized": True}
    values.update(overrides)
    return update_issue(transport, transport.identity(), cfg or config(), UpdateRequest(**values))


class ClassicScopePermissionTests(unittest.TestCase):
    def test_classic_repo_scope_alone_is_not_target_permission(self):
        transport = StatefulTransport()
        transport.repository = {key: value for key, value in transport.repository.items() if key != "permissions"}
        transport.repository["permissions"] = None
        transport.auth = AuthEvidence(method="oauth", actor="octocat", scopes=["repo"])
        transport.write_routes = {}
        with self.assertRaises(DevflowError) as raised:
            create_issue(
                transport,
                transport.identity(),
                config(),
                CreateRequest(
                    title="A task",
                    body="## Problem\nA problem.",
                    search_terms=["task"],
                    authorized=True,
                ),
            )
        self.assertEqual(raised.exception.code, PERMISSION_UNKNOWN)
        self.assertEqual(transport.write_calls, [])

    def test_authorization_evidence_separates_credential_and_target_permission(self):
        transport = StatefulTransport()
        result = create_issue(
            transport,
            transport.identity(),
            config(),
            CreateRequest(
                title="A task",
                body="## Problem\nA problem.",
                search_terms=["task"],
                authorized=True,
            ),
        )
        evidence = result["evidence"]["authorization"]
        self.assertIn("credential_method", evidence)
        self.assertIn("credential_scopes", evidence)
        self.assertIn("target_permission_state", evidence)
        self.assertEqual(evidence["target_permission_state"], "allowed")


class ExecutionOwnerTests(unittest.TestCase):
    def test_lifecycle_update_checks_existing_owner(self):
        transport = StatefulTransport()
        transport.issue["assignees"] = [{"login": "alice"}]
        with self.assertRaises(DevflowError) as raised:
            update(transport, status="Todo")
        self.assertEqual(raised.exception.code, CONFLICT)
        self.assertEqual(transport.write_calls, [])

    def test_snapshot_update_checks_existing_owner(self):
        transport = StatefulTransport()
        transport.issue["assignees"] = [{"login": "alice"}]
        with self.assertRaises(DevflowError) as raised:
            update(transport, snapshot="- Status: Todo")
        self.assertEqual(raised.exception.code, CONFLICT)
        self.assertEqual(transport.write_calls, [])

    def test_existing_owner_name_cannot_bypass_actor_conflict(self):
        transport = StatefulTransport()
        transport.issue["assignees"] = [{"login": "alice"}]
        with self.assertRaises(DevflowError) as raised:
            update(transport, title="New", owner="alice")
        self.assertEqual(raised.exception.code, CONFLICT)
        self.assertEqual(transport.write_calls, [])

    def test_existing_owner_name_with_takeover_is_explicit_override(self):
        transport = StatefulTransport()
        transport.issue["assignees"] = [{"login": "alice"}]
        result = update(transport, title="New", owner="alice", take_ownership=True)
        self.assertEqual(result["outcome"], "confirmed_success")
        contract = result["evidence"]["owner_contract"]
        self.assertEqual(contract["execution_owner_state"], "explicit_override")
        self.assertFalse(contract["session_lock_claimed"])

    def test_multiple_assignees_require_explicit_takeover(self):
        transport = StatefulTransport()
        transport.issue["assignees"] = [{"login": "alice"}, {"login": "bob"}]
        with self.assertRaises(DevflowError) as raised:
            update(transport, title="New", owner="bob")
        self.assertEqual(raised.exception.code, CONFLICT)
        self.assertEqual(transport.write_calls, [])
        result = update(transport, title="New", owner="bob", take_ownership=True)
        self.assertEqual(result["outcome"], "confirmed_success")
        self.assertEqual([item["login"] for item in transport.issue["assignees"]], ["bob"])

    def test_owner_contract_is_reported_separately_from_actor(self):
        transport = StatefulTransport()
        transport.issue["assignees"] = [{"login": "octocat"}]
        result = update(transport, status="Todo")
        owner = result["evidence"]["owner_contract"]
        self.assertEqual(owner["authenticated_actor"], "octocat")
        self.assertEqual(owner["assignee"], "octocat")
        self.assertEqual(owner["execution_owner_state"], "self")


class FieldProtectionTests(unittest.TestCase):
    def test_field_values_are_read_with_pagination(self):
        transport = StatefulTransport()
        transport.field_values = [
            {"issue_field_id": 11, "issue_field_name": "Risk", "data_type": "single_select", "value": "Standard"},
            {"issue_field_id": 12, "issue_field_name": "Note", "data_type": "text", "value": "keep me"},
            {"issue_field_id": 13, "issue_field_name": "Extra", "data_type": "number", "value": 7},
        ]
        transport.field_values_get = transport.field_values[:2]
        transport.field_values_list = list(transport.field_values)
        result = update(transport, risk="High-risk")
        self.assertEqual(result["outcome"], "confirmed_success")
        values = {item["issue_field_id"]: item["value"] for item in transport.field_values}
        self.assertEqual(values[13], 7)
        self.assertTrue(
            any(method == "POST" and path.endswith("/issue-field-values") for method, path, _ in transport.write_calls)
        )

    def test_concurrent_unrelated_field_change_is_reported(self):
        transport = StatefulTransport()
        original = transport.set_issue_field_values

        def set_with_concurrent_change(owner, name, number, values):
            response = original(owner, name, number, values)
            for item in transport.field_values:
                if item["issue_field_id"] == 12:
                    item["value"] = "changed by another writer"
            return response

        transport.set_issue_field_values = set_with_concurrent_change
        result = update(transport, risk="High-risk")
        self.assertIn("fields_preserved:12", result["failed"])
        self.assertEqual(result["outcome"], "partial_success")
        self.assertTrue(any("concurrently" in warning for warning in result["warnings"]))

    def test_unreadable_existing_field_shape_refuses_write(self):
        transport = StatefulTransport()
        transport.field_values = [
            {"issue_field_id": 11, "issue_field_name": "Risk", "data_type": "single_select", "value": "Standard"},
            {"issue_field_id": 12, "issue_field_name": "Broken", "data_type": "unknown", "value": {"nested": True}},
        ]
        with self.assertRaises(DevflowError) as raised:
            update(transport, risk="High-risk")
        self.assertEqual(raised.exception.code, CAPABILITY_MISSING)
        self.assertEqual(transport.write_calls, [])


class RelationshipIdentityTests(unittest.TestCase):
    def test_foreign_same_number_relation_is_not_treated_as_existing(self):
        transport = StatefulTransport()
        transport.blocked_by = [
            {
                "number": 30,
                "id": 9999,
                "repository_url": "https://api.github.com/repos/other/repo",
            }
        ]
        result = update(transport, add_blocked_by=[30])
        self.assertEqual(result["outcome"], "confirmed_success")
        self.assertTrue(
            any(method == "POST" and "dependencies/blocked_by" in path for method, path, _ in transport.write_calls)
        )
        self.assertIn("blocked_by+:30", result["verified"])
        self.assertIn("foreign_relationships", result["evidence"])

    def test_relation_without_identity_is_unverified(self):
        transport = StatefulTransport()

        def add_without_identity(owner, name, number, issue_id):
            transport.blocked_by.append({"number": 30})
            return {"blocked_by": list(transport.blocked_by)}

        transport.add_blocked_by = add_without_identity
        result = update(transport, add_blocked_by=[30])
        self.assertIn("blocked_by+:30", result["unverified"])

    def test_remove_does_not_delete_foreign_same_number_relation(self):
        transport = StatefulTransport()
        transport.blocked_by = [
            {
                "number": 30,
                "id": 9999,
                "repository_url": "https://api.github.com/repos/other/repo",
            }
        ]
        result = update(transport, remove_blocked_by=[30])
        self.assertFalse(
            any(method == "DELETE" and "dependencies/blocked_by" in path for method, path, _ in transport.write_calls)
        )
        self.assertIn("blocked_by-:30", result["verified"])
        self.assertTrue(result["evidence"]["foreign_relationships"])


class UnknownCreateReconciliationTests(unittest.TestCase):
    def _request(self):
        return CreateRequest(
            title="Implement native status query",
            body="## Problem\nA problem.",
            search_terms=["native status"],
            allow_duplicate_candidates=True,
            authorized=True,
        )

    def _unknown_create(self, transport):
        transport.fail_writes[("POST", "/repos/owner/repo/issues")] = DevflowError(
            "RESULT_UNKNOWN", "timeout", {}
        )

    def _candidate(self, **overrides):
        item = {
            "number": 80,
            "title": "Implement native status query",
            "body": "## Problem\nA problem.",
            "state": "open",
            "html_url": "https://github.com/owner/repo/issues/80",
            "repository_url": "https://api.github.com/repos/owner/repo",
            "created_at": "2099-01-01T00:00:00Z",
            "user": {"login": "octocat"},
        }
        item.update(overrides)
        return item

    def test_incomplete_results_stays_unknown(self):
        transport = StatefulTransport()
        self._unknown_create(transport)
        transport.search_response = {
            "items": [self._candidate()],
            "total_count": 1,
            "incomplete_results": True,
        }
        result = create_issue(transport, transport.identity(), config(), self._request())
        self.assertEqual(result["outcome"], "unknown")

    def test_truncated_result_set_stays_unknown(self):
        transport = StatefulTransport()
        self._unknown_create(transport)
        transport.search_response = {
            "items": [self._candidate()],
            "total_count": 2,
            "incomplete_results": False,
        }
        result = create_issue(transport, transport.identity(), config(), self._request())
        self.assertEqual(result["outcome"], "unknown")

    def test_inconsistent_total_count_stays_unknown(self):
        transport = StatefulTransport()
        self._unknown_create(transport)
        transport.search_response = {
            "items": [self._candidate()],
            "total_count": 0,
            "incomplete_results": False,
        }
        result = create_issue(transport, transport.identity(), config(), self._request())
        self.assertEqual(result["outcome"], "unknown")

    def test_foreign_repository_candidate_is_not_attributed(self):
        transport = StatefulTransport()
        self._unknown_create(transport)
        transport.search_response = {
            "items": [self._candidate(repository_url="https://api.github.com/repos/other/repo")],
            "total_count": 1,
            "incomplete_results": False,
        }
        result = create_issue(transport, transport.identity(), config(), self._request())
        self.assertEqual(result["outcome"], "unknown")

    def test_candidate_does_not_confirm_creation_attribution(self):
        transport = StatefulTransport()
        self._unknown_create(transport)
        transport.search_response = {
            "items": [self._candidate()],
            "total_count": 1,
            "incomplete_results": False,
        }
        result = create_issue(transport, transport.identity(), config(), self._request())
        self.assertEqual(result["outcome"], "unknown")
        self.assertEqual(result["reconciliation"]["state"], "candidate")
        self.assertEqual(result["reconciliation"]["attribution"], "unverified")
        self.assertEqual(result["reconciliation"]["issue_number"], 80)
        self.assertIn("candidate_verification", result["reconciliation"])

    def test_author_mismatch_candidate_is_not_attributed(self):
        transport = StatefulTransport()
        self._unknown_create(transport)
        transport.search_response = {
            "items": [self._candidate(user={"login": "someone-else"})],
            "total_count": 1,
            "incomplete_results": False,
        }
        result = create_issue(transport, transport.identity(), config(), self._request())
        self.assertEqual(result["outcome"], "unknown")

    def test_creation_time_before_start_is_not_attributed(self):
        transport = StatefulTransport()
        self._unknown_create(transport)
        transport.search_response = {
            "items": [self._candidate(created_at="2020-01-01T00:00:00Z")],
            "total_count": 1,
            "incomplete_results": False,
        }
        result = create_issue(transport, transport.identity(), config(), self._request())
        self.assertEqual(result["outcome"], "unknown")

    def test_body_mismatch_candidate_is_not_attributed(self):
        transport = StatefulTransport()
        self._unknown_create(transport)
        transport.search_response = {
            "items": [self._candidate(body="different body")],
            "total_count": 1,
            "incomplete_results": False,
        }
        result = create_issue(transport, transport.identity(), config(), self._request())
        self.assertEqual(result["outcome"], "unknown")


class MultiStepStopTests(unittest.TestCase):
    def test_patch_failure_stops_later_field_write(self):
        transport = StatefulTransport()
        transport.fail_writes[("PATCH", "/repos/owner/repo/issues/42")] = DevflowError(
            "PERMISSION_DENIED", "denied", {}
        )
        result = update(transport, status="Todo", risk="Standard")
        methods = [(method, path) for method, path, _ in transport.write_calls]
        self.assertEqual(methods, [("PATCH", "/repos/owner/repo/issues/42")])
        self.assertIn("risk", result["not_attempted"])
        self.assertEqual(result["outcome"], "confirmed_failure")

    def test_unknown_patch_not_applied_stops_later_write(self):
        transport = StatefulTransport()
        original = transport.update_issue

        def unknown_without_apply(owner, name, number, payload):
            transport.write_calls.append(
                ("PATCH", "/repos/owner/repo/issues/%d" % number, payload)
            )
            raise DevflowError("RESULT_UNKNOWN", "timeout", {})

        transport.update_issue = unknown_without_apply
        result = update(transport, title="New", risk="Standard")
        methods = [(method, path) for method, path, _ in transport.write_calls]
        self.assertEqual(methods, [("PATCH", "/repos/owner/repo/issues/42")])
        self.assertIn("risk", result["not_attempted"])

    def test_compatible_state_is_reported_when_label_step_not_attempted(self):
        transport = StatefulTransport()
        transport.repo_labels = [
            {"name": name, "color": "ededed", "description": ""} for name in LIFECYCLE_LABEL_NAMES
        ]
        transport.labels = ["devflow:status/backlog", "devflow:kind/feature"]
        cfg = config(lifecycle="labels", mode="native_fields", tier="compatible")
        transport.fail_writes[("POST", "/repos/owner/repo/issues/42/issue-field-values")] = DevflowError(
            "PERMISSION_DENIED", "denied", {}
        )
        result = update(transport, cfg, status="Done", risk="Standard")
        self.assertIn("state", result["verified"])
        self.assertIn("status", result["not_attempted"])
        self.assertEqual(result["outcome"], "partial_success")

    def test_label_setup_stops_after_first_failed_create(self):
        transport = StatefulTransport()
        cfg = config(lifecycle="labels", mode="labels", tier="compatible")
        first = sorted(
            item["name"] for item in label_catalog(cfg)
        )[0]
        transport.fail_writes[("POST", "/repos/owner/repo/labels")] = DevflowError(
            "PERMISSION_DENIED", "denied", {}
        )
        result = ensure_labels(transport, transport.identity(), cfg, authorized=True)
        self.assertEqual(len(transport.write_calls), 1)
        self.assertTrue(result["not_attempted"])
        self.assertNotEqual(result["outcome"], "confirmed_success")
        self.assertIn(first, " ".join(result["failed"] + result["not_attempted"]))


class LabelCatalogTests(unittest.TestCase):
    def test_native_lifecycle_with_risk_labels_is_applicable(self):
        cfg = config(lifecycle="native_status", mode="labels", tier="native")
        catalog = label_catalog(cfg)
        self.assertEqual(len(catalog), 3)
        self.assertEqual({item["kind"] for item in catalog}, {"risk"})
        preview = preview_labels(StatefulTransport(), StatefulTransport().identity(), cfg)
        self.assertTrue(preview["applicable"])

    def test_labels_lifecycle_with_native_fields_is_applicable(self):
        cfg = config(lifecycle="labels", mode="native_fields", tier="compatible")
        catalog = label_catalog(cfg)
        self.assertEqual(len(catalog), 7)
        self.assertEqual({item["kind"] for item in catalog}, {"lifecycle"})

    def test_both_label_authorities_produce_ten_labels(self):
        cfg = config(lifecycle="labels", mode="labels", tier="compatible")
        self.assertEqual(len(label_catalog(cfg)), 10)

    def test_no_label_authority_produces_empty_catalog(self):
        self.assertEqual(label_catalog(config()), [])

    def test_ensure_risk_labels_with_native_lifecycle(self):
        transport = StatefulTransport()
        cfg = config(lifecycle="native_status", mode="labels", tier="native")
        result = ensure_labels(transport, transport.identity(), cfg, authorized=True)
        names = {path for method, path, _ in transport.write_calls}
        self.assertEqual(result["outcome"], "confirmed_success")
        self.assertEqual(len(transport.write_calls), 3)
        self.assertFalse(any(path.endswith("devflow:status/backlog") for path in names))


class LabelDefinitionConflictTests(unittest.TestCase):
    def _cfg(self):
        return config(lifecycle="labels", mode="labels", tier="compatible")

    def test_color_only_difference_is_not_semantic_conflict(self):
        transport = StatefulTransport()
        transport.repo_labels = [{"name": "devflow:status/backlog", "color": "000000", "description": "Captured but not ready"}]
        result = preview_labels(transport, transport.identity(), self._cfg())
        item = next(item for item in result["items"] if item["name"] == "devflow:status/backlog")
        self.assertEqual(item["conflict_type"], "color_only")

    def test_semantic_description_conflict_requires_explicit_acceptance(self):
        transport = StatefulTransport()
        transport.repo_labels = [{"name": "devflow:status/backlog", "color": "6e7781", "description": "A different meaning"}]
        with self.assertRaises(DevflowError) as raised:
            ensure_labels(transport, transport.identity(), self._cfg(), authorized=True)
        self.assertEqual(raised.exception.code, CONFLICT)
        self.assertEqual(transport.write_calls, [])
        result = ensure_labels(
            transport,
            transport.identity(),
            self._cfg(),
            authorized=True,
            accept_existing_definitions=True,
        )
        self.assertEqual(result["outcome"], "confirmed_success")

    def test_unknown_definition_shape_requires_explicit_acceptance(self):
        transport = StatefulTransport()
        transport.repo_labels = [{"name": "devflow:status/backlog", "color": None, "description": None}]
        with self.assertRaises(DevflowError) as raised:
            ensure_labels(transport, transport.identity(), self._cfg(), authorized=True)
        self.assertEqual(raised.exception.code, CONFLICT)
        self.assertEqual(transport.write_calls, [])


class SnapshotContractTests(unittest.TestCase):
    def test_dated_snapshot_heading_is_replaced(self):
        body = "## Problem\nA problem.\n\n## Current snapshot (2026-12-13)\n- old\n\n## Decision log\n- history"
        updated = replace_snapshot(body, "- new")
        self.assertIn("## Current snapshot\n\n- new", updated)
        self.assertNotIn("## Current snapshot (2026-12-13)", updated)
        self.assertIn("## Decision log\n- history", updated)

    def test_multiple_snapshot_candidates_are_refused(self):
        body = "## Current snapshot\n- a\n\n## Current snapshot (2026-12-13)\n- b\n"
        with self.assertRaises(DevflowError) as raised:
            replace_snapshot(body, "- c")
        self.assertEqual(raised.exception.code, POLICY_REFUSED)

    def test_fenced_pseudo_heading_is_ignored(self):
        body = "```markdown\n## Current snapshot\n```\n\n## Current snapshot (2026-12-13)\n- old\n"
        updated = replace_snapshot(body, "- new")
        self.assertIn("```markdown\n## Current snapshot\n```", updated)
        self.assertIn("## Current snapshot\n\n- new", updated)
        self.assertNotIn("- old", updated)

    def test_four_backtick_fence_ignores_inner_three_backtick_heading(self):
        body = "````markdown\n```\n## Current snapshot\n```\n````\n\n## Current snapshot (2026-12-13)\n- old\n"
        updated = replace_snapshot(body, "- new")
        self.assertIn("````markdown\n```\n## Current snapshot\n```\n````", updated)
        self.assertIn("## Current snapshot\n\n- new", updated)
        self.assertNotIn("- old", updated)

    def test_h1_heading_ends_snapshot_section(self):
        body = "## Current snapshot\n- old\n# Appendix\nKeep this.\n"
        updated = replace_snapshot(body, "- new")
        self.assertIn("## Current snapshot\n\n- new", updated)
        self.assertIn("# Appendix\nKeep this.", updated)
        self.assertNotIn("- old", updated)

    def test_unclosed_fence_is_refused(self):
        body = "```markdown\n## Current snapshot\n- old\n"
        with self.assertRaises(DevflowError) as raised:
            replace_snapshot(body, "- new")
        self.assertEqual(raised.exception.code, POLICY_REFUSED)

    def test_missing_snapshot_heading_is_refused(self):
        with self.assertRaises(DevflowError) as raised:
            replace_snapshot("## Problem\nNo snapshot here.", "- new")
        self.assertEqual(raised.exception.code, POLICY_REFUSED)


if __name__ == "__main__":
    unittest.main()
