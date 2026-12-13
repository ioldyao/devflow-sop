from __future__ import annotations

import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from devflow.cli import main
from devflow.config import no_policy_config, validate_config
from devflow.errors import (
    AUTHORITY_UNAVAILABLE,
    GH_API_ERROR,
    CAPABILITY_MISSING,
    CONFLICT,
    IDENTITY_MISMATCH,
    PERMISSION_DENIED,
    PERMISSION_UNKNOWN,
    POLICY_REFUSED,
    READ_ONLY_VIOLATION,
    RESULT_UNKNOWN,
    STALE_SNAPSHOT,
    DevflowError,
)
from devflow.issues import CreateRequest, UpdateRequest, create_issue, update_issue
from devflow.labels import ensure_labels, preview_labels
from devflow.lifecycle import body_sha256, replace_snapshot
from devflow.status import build_status
from devflow.transport import AuthEvidence, GhTransport
from tests.stateful import (
    BODY,
    LIFECYCLE_LABEL_NAMES,
    RISK_LABEL_NAMES,
    StatefulTransport,
)
from tests.support import fixture_text, make_identity, standard_transport, valid_config


def make_config(
    lifecycle: str = "native_status",
    mode: str = "native_fields",
    tier: str | None = None,
):
    if tier is None:
        tier = "compatible" if lifecycle == "labels" else "native"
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


def add_compatible_labels(transport: StatefulTransport) -> None:
    for name in LIFECYCLE_LABEL_NAMES + RISK_LABEL_NAMES:
        transport.repo_labels.append({"name": name, "color": "ededed", "description": None})


def base_create(**overrides) -> CreateRequest:
    values = {
        "title": "Implement native status query",
        "body": "## Problem\nA problem.\n\n## Acceptance\nDone when it works.",
        "search_terms": ["native status"],
        "authorized": True,
    }
    values.update(overrides)
    return CreateRequest(**values)


class CreateTests(unittest.TestCase):
    def test_create_requires_explicit_authorization(self):
        transport = StatefulTransport()
        with self.assertRaises(DevflowError) as raised:
            create_issue(transport, transport.identity(), make_config(), base_create(authorized=False))
        self.assertEqual(raised.exception.code, POLICY_REFUSED)
        self.assertEqual(transport.write_calls, [])

    def test_raw_policy_refused(self):
        transport = StatefulTransport()
        with self.assertRaises(DevflowError) as raised:
            create_issue(transport, transport.identity(), no_policy_config(), base_create())
        self.assertEqual(raised.exception.code, POLICY_REFUSED)
        self.assertEqual(transport.write_calls, [])

    def test_identity_mismatch_refused(self):
        transport = StatefulTransport()
        identity = transport.identity()
        identity.policy_match = False
        with self.assertRaises(DevflowError) as raised:
            create_issue(transport, identity, make_config(), base_create())
        self.assertEqual(raised.exception.code, IDENTITY_MISMATCH)
        self.assertEqual(transport.write_calls, [])

    def test_unknown_permission_refused_before_mutation(self):
        transport = StatefulTransport(permissions={})
        transport.auth = AuthEvidence(method="github_app", actor="bot", scopes=[])
        with self.assertRaises(DevflowError) as raised:
            create_issue(transport, transport.identity(), make_config(), base_create())
        self.assertEqual(raised.exception.code, PERMISSION_UNKNOWN)
        self.assertEqual(transport.write_calls, [])

    def test_insufficient_permission_denied_before_mutation(self):
        transport = StatefulTransport(permissions={"pull": True})
        with self.assertRaises(DevflowError) as raised:
            create_issue(transport, transport.identity(), make_config(), base_create())
        self.assertEqual(raised.exception.code, PERMISSION_DENIED)
        self.assertEqual(transport.write_calls, [])

    def test_create_native_success(self):
        transport = StatefulTransport()
        request = base_create(
            issue_type="Feature",
            status="Todo",
            risk="Standard",
            labels=["devflow:kind/feature"],
            owner="octocat",
        )
        result = create_issue(transport, transport.identity(), make_config(), request)
        self.assertEqual(result["outcome"], "confirmed_success")
        self.assertEqual(len(transport.write_calls), 1)
        self.assertIn("title", result["verified"])
        self.assertIn("status", result["verified"])
        self.assertIn("type", result["verified"])
        self.assertIn("risk", result["verified"])
        self.assertIn("owner", result["verified"])

    def test_create_silent_type_drop_is_partial(self):
        transport = StatefulTransport()
        transport.silent_drop = {"type"}
        result = create_issue(
            transport,
            transport.identity(),
            make_config(),
            base_create(issue_type="Feature"),
        )
        self.assertEqual(result["outcome"], "partial_success")
        self.assertIn("type", result["failed"])

    def test_create_unknown_response_records_candidate_but_not_attribution(self):
        transport = StatefulTransport()
        transport.lose_writes.add(("POST", "/repos/owner/repo/issues"))
        result = create_issue(transport, transport.identity(), make_config(), base_create())
        self.assertEqual(result["outcome"], "unknown")
        self.assertEqual(result["reconciliation"]["state"], "candidate")
        self.assertEqual(result["reconciliation"]["attribution"], "unverified")
        self.assertIn("candidate_verification", result["reconciliation"])
        self.assertEqual(len(transport.write_calls), 1)

    def test_create_unknown_without_match_is_not_retried(self):
        transport = StatefulTransport()
        transport.fail_writes[("POST", "/repos/owner/repo/issues")] = DevflowError(
            RESULT_UNKNOWN, "timeout", {}
        )
        result = create_issue(transport, transport.identity(), make_config(), base_create())
        self.assertEqual(result["outcome"], "unknown")
        self.assertEqual(result["reconciliation"]["state"], "not_found")
        self.assertEqual(len(transport.write_calls), 1)

    def test_create_unknown_ambiguous_match_is_not_retried(self):
        transport = StatefulTransport()
        transport.fail_writes[("POST", "/repos/owner/repo/issues")] = DevflowError(
            RESULT_UNKNOWN, "timeout", {}
        )
        candidate = {
            "title": "Implement native status query",
            "body": base_create().body,
            "state": "open",
            "repository_url": "https://api.github.com/repos/owner/repo",
            "created_at": "2099-01-01T00:00:00Z",
            "user": {"login": "octocat"},
        }
        transport.search_items = [
            {"number": 80, "html_url": "u1", **candidate},
            {"number": 81, "html_url": "u2", **candidate},
        ]
        result = create_issue(
            transport,
            transport.identity(),
            make_config(),
            base_create(allow_duplicate_candidates=True),
        )
        self.assertEqual(result["outcome"], "unknown")
        self.assertEqual(result["reconciliation"]["state"], "ambiguous")
        self.assertEqual(len(transport.write_calls), 1)

    def test_create_requires_duplicate_search_terms(self):
        transport = StatefulTransport()
        with self.assertRaises(DevflowError) as raised:
            create_issue(
                transport,
                transport.identity(),
                make_config(),
                base_create(search_terms=[]),
            )
        self.assertEqual(raised.exception.code, POLICY_REFUSED)
        self.assertEqual(transport.write_calls, [])

    def test_create_requires_duplicate_acknowledgement(self):
        transport = StatefulTransport()
        transport.search_items = [
            {"number": 99, "title": "Native status query", "state": "open", "html_url": "u"}
        ]
        with self.assertRaises(DevflowError) as raised:
            create_issue(transport, transport.identity(), make_config(), base_create())
        self.assertEqual(raised.exception.code, POLICY_REFUSED)
        self.assertEqual(transport.write_calls, [])
        result = create_issue(
            transport,
            transport.identity(),
            make_config(),
            base_create(allow_duplicate_candidates=True),
        )
        self.assertEqual(result["outcome"], "confirmed_success")

    def test_create_rejects_terminal_initial_status(self):
        transport = StatefulTransport()
        with self.assertRaises(DevflowError) as raised:
            create_issue(
                transport,
                transport.identity(),
                make_config(),
                base_create(status="Done"),
            )
        self.assertEqual(raised.exception.code, POLICY_REFUSED)
        self.assertEqual(transport.write_calls, [])

    def test_create_rejects_unknown_risk_before_write(self):
        transport = StatefulTransport()
        with self.assertRaises(DevflowError) as raised:
            create_issue(
                transport,
                transport.identity(),
                make_config(),
                base_create(risk="Extreme"),
            )
        self.assertEqual(raised.exception.code, POLICY_REFUSED)
        self.assertEqual(transport.write_calls, [])

    def test_create_with_parent_verifies_relationship(self):
        transport = StatefulTransport()
        result = create_issue(
            transport,
            transport.identity(),
            make_config(),
            base_create(parent=42),
        )
        self.assertEqual(result["outcome"], "confirmed_success")
        self.assertIn("parent", result["verified"])
        self.assertEqual(transport.sub_issues[0]["number"], max(transport.issues))

    def test_create_rejects_lifecycle_label_when_native_status_is_authoritative(self):
        transport = StatefulTransport()
        with self.assertRaises(DevflowError) as raised:
            create_issue(
                transport,
                transport.identity(),
                make_config(),
                base_create(labels=["devflow:status/todo"]),
            )
        self.assertEqual(raised.exception.code, POLICY_REFUSED)
        self.assertEqual(transport.write_calls, [])


class UpdateTests(unittest.TestCase):
    def _update(self, transport, config, **overrides):
        values = {"issue_number": 42, "authorized": True}
        values.update(overrides)
        return update_issue(transport, transport.identity(), config, UpdateRequest(**values))

    def test_conflict_on_expected_updated_at(self):
        transport = StatefulTransport()
        with self.assertRaises(DevflowError) as raised:
            self._update(transport, make_config(), title="New", expect_updated_at="2020-01-01T00:00:00Z")
        self.assertEqual(raised.exception.code, CONFLICT)
        self.assertEqual(transport.write_calls, [])

    def test_stale_snapshot_on_expected_body_hash(self):
        transport = StatefulTransport()
        with self.assertRaises(DevflowError) as raised:
            self._update(
                transport,
                make_config(),
                snapshot="- Status: Todo",
                expect_body_sha256="deadbeef",
            )
        self.assertEqual(raised.exception.code, STALE_SNAPSHOT)
        self.assertEqual(transport.write_calls, [])

    def test_owner_conflict_requires_takeover(self):
        transport = StatefulTransport()
        transport.issue["assignees"] = [{"login": "alice"}]
        with self.assertRaises(DevflowError) as raised:
            self._update(transport, make_config(), owner="bob")
        self.assertEqual(raised.exception.code, CONFLICT)
        self.assertEqual(transport.write_calls, [])
        result = self._update(transport, make_config(), owner="bob", take_ownership=True)
        self.assertEqual(result["outcome"], "confirmed_success")
        self.assertIn("owner", result["verified"])

    def test_update_native_status_and_snapshot_only(self):
        transport = StatefulTransport()
        result = self._update(
            transport,
            make_config(),
            status="In progress",
            snapshot="- Status: In progress\n- Next: continue",
            expect_updated_at="2026-12-13T00:00:00Z",
            expect_body_sha256=body_sha256(BODY),
        )
        self.assertEqual(result["outcome"], "confirmed_success")
        self.assertIn("status", result["verified"])
        self.assertIn("state", result["verified"])
        self.assertIn("body", result["verified"])
        self.assertIn("## Decision log\n- Keep history.", transport.issue["body"])
        self.assertIn("- Status: In progress", transport.issue["body"])
        self.assertNotIn("- Status: Backlog", transport.issue["body"])

    def test_compatible_close_and_reopen_consistency(self):
        transport = StatefulTransport()
        add_compatible_labels(transport)
        transport.labels = ["devflow:status/backlog", "devflow:kind/feature"]
        config = make_config(lifecycle="labels", mode="labels")
        closed = self._update(transport, config, status="Done")
        self.assertEqual(closed["outcome"], "confirmed_success")
        self.assertEqual(transport.issue["state"], "closed")
        self.assertEqual(transport.issue["state_reason"], "completed")
        self.assertIn("devflow:status/done", transport.labels)
        self.assertNotIn("devflow:status/backlog", transport.labels)
        reopened = self._update(transport, config, status="Todo")
        self.assertEqual(reopened["outcome"], "confirmed_success")
        self.assertEqual(transport.issue["state"], "open")
        self.assertEqual(transport.issue["state_reason"], "reopened")
        self.assertIn("devflow:status/todo", transport.labels)
        self.assertNotIn("devflow:status/done", transport.labels)

    def test_native_risk_write_preserves_unrelated_field(self):
        transport = StatefulTransport()
        result = self._update(transport, make_config(), risk="High-risk")
        self.assertEqual(result["outcome"], "confirmed_success")
        self.assertIn("risk", result["verified"])
        self.assertIn("fields_preserved:12", result["verified"])
        values = {item["issue_field_id"]: item["value"] for item in transport.field_values}
        self.assertEqual(values[11], "High-risk")
        self.assertEqual(values[12], "keep me")

    def test_missing_risk_field_stops_before_write(self):
        transport = StatefulTransport()
        transport.field_defs = {
            "repository": {"issueFields": {"totalCount": 0, "pageInfo": {"hasNextPage": False}, "nodes": []}}
        }
        with self.assertRaises(DevflowError) as raised:
            self._update(transport, make_config(), risk="Standard")
        self.assertEqual(raised.exception.code, CAPABILITY_MISSING)
        self.assertEqual(transport.write_calls, [])

    def test_duplicate_status_requires_reference(self):
        transport = StatefulTransport()
        with self.assertRaises(DevflowError) as raised:
            self._update(transport, make_config(), status="Duplicate")
        self.assertEqual(raised.exception.code, POLICY_REFUSED)
        self.assertEqual(transport.write_calls, [])
        result = self._update(transport, make_config(), status="Duplicate", duplicate_of=57)
        self.assertEqual(result["outcome"], "confirmed_success")
        self.assertIn("duplicate_reference", result["verified"])
        self.assertEqual(transport.issue["state"], "closed")
        self.assertEqual(transport.issue["state_reason"], "duplicate")

    def test_already_satisfied_write_reports_no_new_effect(self):
        transport = StatefulTransport()
        transport.issue["state"] = "closed"
        transport.issue["state_reason"] = "duplicate"
        transport.issue["status"] = {"name": "Duplicate", "category": "duplicate"}
        transport.issue["duplicate_of"] = {"number": 57, "url": "https://example/57"}
        transport.fail_writes[("PATCH", "/repos/owner/repo/issues/42")] = DevflowError(
            GH_API_ERROR, "validation failed", {"status": 422}
        )
        result = self._update(transport, make_config(), status="Duplicate", duplicate_of=57)
        self.assertEqual(result["outcome"], "confirmed_success")
        self.assertEqual(result["evidence"]["already_satisfied"][0]["operation"], "patch")
        self.assertEqual(result["evidence"]["errors"][0]["error"]["detail"]["status"], 422)
        self.assertIn("already satisfied", " ".join(result["warnings"]))

    def test_duplicate_reference_unreadable_is_not_confirmed(self):
        transport = StatefulTransport()
        transport.issue_duplicate_of = lambda owner, name, number: None
        result = self._update(transport, make_config(), status="Duplicate", duplicate_of=57)
        self.assertEqual(result["outcome"], "partial_success")
        self.assertIn("duplicate_reference", result["unverified"])

    def test_partial_status_success_then_label_failure(self):
        transport = StatefulTransport()
        add_compatible_labels(transport)
        transport.labels = ["devflow:status/backlog", "devflow:kind/feature"]
        config = make_config(lifecycle="labels", mode="labels")
        transport.fail_writes[
            ("DELETE", "/repos/owner/repo/issues/42/labels/devflow:status/backlog")
        ] = DevflowError("PERMISSION_DENIED", "denied", {})
        result = self._update(transport, config, status="Done")
        self.assertEqual(result["outcome"], "partial_success")
        self.assertIn("status", result["failed"])
        self.assertIn("state", result["verified"])
        self.assertIn("label+:devflow:status/done", result["verified"])
        self.assertIn("label-:devflow:status/backlog", result["failed"])

    def test_unknown_patch_result_verified_by_post_read(self):
        transport = StatefulTransport()
        transport.lose_writes.add(("PATCH", "/repos/owner/repo/issues/42"))
        result = self._update(transport, make_config(), title="New title")
        self.assertEqual(result["outcome"], "confirmed_success")
        self.assertIn("title", result["verified"])
        self.assertEqual(len(transport.write_calls), 1)

    def test_unknown_patch_not_applied_is_confirmed_failure(self):
        transport = StatefulTransport()
        transport.fail_writes[("PATCH", "/repos/owner/repo/issues/42")] = DevflowError(
            RESULT_UNKNOWN, "timeout", {}
        )
        result = self._update(transport, make_config(), title="New title")
        self.assertEqual(result["outcome"], "confirmed_failure")
        self.assertIn("title", result["failed"])

    def test_dependency_and_sub_issue_add_remove(self):
        transport = StatefulTransport()
        added = self._update(
            transport,
            make_config(),
            add_blocked_by=[30],
            add_sub_issues=[55],
        )
        self.assertEqual(added["outcome"], "confirmed_success")
        self.assertIn("blocked_by+:30", added["verified"])
        self.assertIn("sub_issue+:55", added["verified"])
        removed = self._update(
            transport,
            make_config(),
            remove_blocked_by=[30],
            remove_sub_issues=[55],
        )
        self.assertEqual(removed["outcome"], "confirmed_success")
        self.assertIn("blocked_by-:30", removed["verified"])
        self.assertIn("sub_issue-:55", removed["verified"])

    def test_direct_lifecycle_label_edit_is_refused(self):
        transport = StatefulTransport()
        add_compatible_labels(transport)
        transport.labels = ["devflow:status/backlog"]
        config = make_config(lifecycle="labels", mode="labels")
        with self.assertRaises(DevflowError) as raised:
            self._update(transport, config, add_labels=["devflow:status/todo"])
        self.assertEqual(raised.exception.code, POLICY_REFUSED)
        self.assertEqual(transport.write_calls, [])

    def test_invalid_status_and_risk_refused_before_write(self):
        transport = StatefulTransport()
        with self.assertRaises(DevflowError) as raised:
            self._update(transport, make_config(), status="Shipped")
        self.assertEqual(raised.exception.code, POLICY_REFUSED)
        with self.assertRaises(DevflowError) as raised:
            self._update(transport, make_config(), risk="Extreme")
        self.assertEqual(raised.exception.code, POLICY_REFUSED)
        self.assertEqual(transport.write_calls, [])

    def test_duplicate_reference_without_status_refused(self):
        transport = StatefulTransport()
        with self.assertRaises(DevflowError) as raised:
            self._update(transport, make_config(), duplicate_of=57)
        self.assertEqual(raised.exception.code, POLICY_REFUSED)
        self.assertEqual(transport.write_calls, [])

    def test_permission_read_from_repository_when_identity_lacks_it(self):
        transport = StatefulTransport()
        identity = transport.identity()
        identity.repository["permissions"] = None
        result = create_issue(transport, identity, make_config(), base_create())
        self.assertEqual(result["outcome"], "confirmed_success")
        self.assertEqual(
            result["evidence"]["authorization"]["target_permission_state"], "allowed"
        )
        self.assertIn("repository.permissions", result["evidence"]["authorization"]["target_permission_source"])

    def test_incomplete_label_read_stops_update(self):
        transport = StatefulTransport()
        from devflow.transport import Paginated

        original = transport.rest_list

        def incomplete(path, params=None, max_pages=10, per_page=100):
            if path.endswith("/labels"):
                return Paginated([], 1, False, True)
            return original(path, params, max_pages, per_page)

        transport.rest_list = incomplete
        with self.assertRaises(DevflowError) as raised:
            self._update(transport, make_config(), title="New")
        self.assertEqual(raised.exception.code, CAPABILITY_MISSING)
        self.assertEqual(transport.write_calls, [])


class LabelSetupTests(unittest.TestCase):
    def test_preview_is_read_only(self):
        transport = StatefulTransport()
        add_compatible_labels(transport)
        transport.repo_labels = [item for item in transport.repo_labels if item["name"] != "devflow:risk/high"]
        config = make_config(lifecycle="labels", mode="labels")
        result = preview_labels(transport, transport.identity(), config)
        self.assertTrue(result["applicable"])
        self.assertEqual(result["missing"], ["devflow:risk/high"])
        self.assertEqual(transport.write_calls, [])

    def test_preview_not_applicable_for_native_authority(self):
        transport = StatefulTransport()
        result = preview_labels(transport, transport.identity(), make_config())
        self.assertFalse(result["applicable"])

    def test_ensure_requires_authorization(self):
        transport = StatefulTransport()
        config = make_config(lifecycle="labels", mode="labels")
        with self.assertRaises(DevflowError) as raised:
            ensure_labels(transport, transport.identity(), config, authorized=False)
        self.assertEqual(raised.exception.code, POLICY_REFUSED)
        self.assertEqual(transport.write_calls, [])

    def test_ensure_creates_only_missing_and_preserves_existing(self):
        transport = StatefulTransport()
        transport.repo_labels = [
            {"name": "devflow:status/backlog", "color": "000000", "description": "custom"}
        ]
        config = make_config(lifecycle="labels", mode="labels")
        result = ensure_labels(
            transport,
            transport.identity(),
            config,
            authorized=True,
            accept_existing_definitions=True,
        )
        self.assertEqual(result["outcome"], "confirmed_success")
        self.assertIn("preserved:devflow:status/backlog", result["verified"])
        self.assertNotIn(
            ("POST", "/repos/owner/repo/labels", {"name": "devflow:status/backlog", "color": "6e7781", "description": "Captured but not ready"}),
            transport.write_calls,
        )
        by_name = {item["name"]: item for item in transport.repo_labels}
        self.assertEqual(by_name["devflow:status/backlog"]["color"], "000000")
        self.assertIn("devflow:risk/high", by_name)


class TransportBoundaryTests(unittest.TestCase):
    def test_generic_write_method_is_rejected(self):
        transport = GhTransport(binary="gh")
        with self.assertRaises(DevflowError) as raised:
            transport._rest_write("GET", "/repos/owner/repo/issues", {})
        self.assertEqual(raised.exception.code, READ_ONLY_VIOLATION)
        with self.assertRaises(DevflowError) as raised:
            transport._rest_write("POST", "/user", {})
        self.assertEqual(raised.exception.code, READ_ONLY_VIOLATION)

    def test_unsupported_payload_fields_are_rejected_before_subprocess(self):
        transport = GhTransport(binary="gh")
        with self.assertRaises(DevflowError) as raised:
            transport.create_issue("owner", "repo", {"title": "x", "admin": True})
        self.assertEqual(raised.exception.code, READ_ONLY_VIOLATION)
        with self.assertRaises(DevflowError) as raised:
            transport.update_issue("owner", "repo", 1, {"labels": ["x"]})
        self.assertEqual(raised.exception.code, READ_ONLY_VIOLATION)

    def test_noncanonical_status_and_state_are_rejected_before_subprocess(self):
        transport = GhTransport(binary="gh")
        with self.assertRaises(DevflowError) as raised:
            transport.update_issue("owner", "repo", 1, {"status": "Shipped"})
        self.assertEqual(raised.exception.code, READ_ONLY_VIOLATION)
        with self.assertRaises(DevflowError) as raised:
            transport.update_issue("owner", "repo", 1, {"state": "archived"})
        self.assertEqual(raised.exception.code, READ_ONLY_VIOLATION)
        with self.assertRaises(DevflowError) as raised:
            transport.update_issue("owner", "repo", 1, {"state_reason": "because"})
        self.assertEqual(raised.exception.code, READ_ONLY_VIOLATION)

    def test_snapshot_replacement_preserves_other_sections(self):
        updated = replace_snapshot(BODY, "- Status: Todo")
        self.assertIn("## Problem\nUsers cannot resume.", updated)
        self.assertIn("## Current snapshot\n\n- Status: Todo", updated)
        self.assertIn("## Decision log\n- Keep history.", updated)
        self.assertNotIn("- Status: Backlog", updated)

    def test_native_type_reads_real_api_type_field(self):
        from devflow.normalize import normalize_issue_type

        self.assertEqual(normalize_issue_type({"type": {"name": "Task"}})["value"], "Task")
        self.assertEqual(normalize_issue_type({"issue_type": {"name": "Bug"}})["value"], "Bug")

    def test_status_exposes_body_hash_without_body(self):
        report = build_status(standard_transport(), make_identity(), valid_config(), 42)
        self.assertIn("body_sha256", report["issue"])
        self.assertNotIn("body", report["issue"])

    def test_http_422_is_definite_but_5xx_is_unknown(self):
        transport = GhTransport(binary="gh")
        with patch(
            "devflow.transport.subprocess.run",
            return_value=subprocess.CompletedProcess([], 1, "HTTP 422: Validation Failed", ""),
        ):
            with self.assertRaises(DevflowError) as raised:
                transport.create_issue("owner", "repo", {"title": "x"})
        self.assertEqual(raised.exception.code, "GH_API_ERROR")
        with patch(
            "devflow.transport.subprocess.run",
            return_value=subprocess.CompletedProcess([], 1, "HTTP 503: unavailable", ""),
        ):
            with self.assertRaises(DevflowError) as raised:
                transport.create_issue("owner", "repo", {"title": "x"})
        self.assertEqual(raised.exception.code, RESULT_UNKNOWN)

    def test_write_report_does_not_echo_body(self):
        transport = StatefulTransport()
        secret_body = "## Problem\nA problem with token ghp_should_not_be_echoed."
        result = create_issue(
            transport,
            transport.identity(),
            make_config(),
            base_create(body=secret_body),
        )
        dumped = json.dumps(result)
        self.assertNotIn("ghp_should_not_be_echoed", dumped)
        self.assertIn("sha256", dumped)


class CliWriteTests(unittest.TestCase):
    def _run(self, argv):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main(argv)
        return code, output.getvalue()

    def test_cli_refuses_no_policy_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(fixture_text("config/valid.json"), encoding="utf-8")
            code, output = self._run(
                [
                    "issue",
                    "update",
                    "--config",
                    str(path),
                    "--issue",
                    "42",
                    "--status",
                    "Todo",
                    "--no-policy",
                    "--json",
                ]
            )
            self.assertEqual(code, 3)
            self.assertEqual(json.loads(output)["error"]["code"], POLICY_REFUSED)

    def test_cli_create_and_update_json(self):
        transport = StatefulTransport()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(json.dumps(_config_payload()), encoding="utf-8")
            with patch("devflow.cli.GhTransport", return_value=transport):
                code, output = self._run(
                    [
                        "issue",
                        "create",
                        "--config",
                        str(path),
                        "--title",
                        "A new task",
                        "--body",
                        "## Problem\nA problem.",
                        "--search-term",
                        "new task",
                        "--authorize",
                        "--json",
                    ]
                )
                self.assertEqual(code, 0, output)
                payload = json.loads(output)
                self.assertEqual(payload["outcome"], "confirmed_success")
                code, output = self._run(
                    [
                        "issue",
                        "update",
                        "--config",
                        str(path),
                        "--issue",
                        "42",
                        "--title",
                        "Updated title",
                        "--authorize",
                        "--json",
                    ]
                )
                self.assertEqual(code, 0, output)
                self.assertEqual(json.loads(output)["outcome"], "confirmed_success")

    def test_cli_conflict_exit_code(self):
        transport = StatefulTransport()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(json.dumps(_config_payload()), encoding="utf-8")
            with patch("devflow.cli.GhTransport", return_value=transport):
                code, output = self._run(
                    [
                        "issue",
                        "update",
                        "--config",
                        str(path),
                        "--issue",
                        "42",
                        "--title",
                        "New",
                        "--expect-updated-at",
                        "2020-01-01T00:00:00Z",
                        "--authorize",
                        "--json",
                    ]
                )
            self.assertEqual(code, 3)
            self.assertEqual(json.loads(output)["error"]["code"], CONFLICT)


def _config_payload() -> dict:
    return {
        "schema": "devflow.project/v1",
        "repository": {
            "id": "R_test",
            "full_name": "owner/repo",
            "integration_branch": "main",
        },
        "lifecycle_authority": "native_status",
        "classification": {
            "mode": "native_fields",
            "risk_field": "Risk",
            "risk_options": {
                "lightweight": "Lightweight",
                "standard": "Standard",
                "high": "High-risk",
            },
        },
        "board": {"tier": "native"},
    }


if __name__ == "__main__":
    unittest.main()
