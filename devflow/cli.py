"""Small explicit CLI for the devflow tools.

Slice A commands are read-only. Slice B write commands are explicit,
policy-bound operations; there is no plugin system and no command framework.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .audit import build_audit
from .capabilities import discover_capabilities
from .config import config_path_for_root, load_config, no_policy_config
from .errors import (
    CONFIG_INVALID,
    CONFIG_MISSING,
    IDENTITY_MISMATCH,
    POLICY_REFUSED,
    TARGET_REQUIRED,
    DevflowError,
)
from .identity import resolve_identity
from .issues import CreateRequest, UpdateRequest, create_issue, update_issue
from .labels import ensure_labels, preview_labels
from .status import build_project_status, build_status
from .transport import GhTransport


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--config", help="project config path; defaults to <repo-root>/.devflow/config.json")
    parser.add_argument("--repo", help="explicit target as owner/name")
    parser.add_argument("--repo-root", default=".", help="local git worktree")
    parser.add_argument("--no-policy", action="store_true", help="raw-facts mode; do not apply project policy")
    parser.add_argument("--json", action="store_true", help="emit JSON")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="devflow", description="devflow GitHub-native project tools")
    parser.add_argument("--version", action="version", version="devflow 0.1.0-slice-b")
    sub = parser.add_subparsers(dest="command", required=True)

    config_parser = sub.add_parser("config", help="load and validate project configuration")
    _add_common(config_parser)
    config_parser.add_argument("action", nargs="?", default="validate", choices=["validate"])

    identity_parser = sub.add_parser("identity", help="resolve current and target repository identity")
    _add_common(identity_parser)

    capabilities_parser = sub.add_parser("capabilities", help="read-only capability discovery")
    _add_common(capabilities_parser)
    capabilities_parser.add_argument("--sample-issue", type=int, help="issue number for sub-issue/dependency probes")

    status_parser = sub.add_parser("status", help="read-only project overview or single-issue status")
    _add_common(status_parser)
    status_parser.add_argument("--issue", type=int, help="issue number for deep status; omit for project overview")

    audit_parser = sub.add_parser("audit", help="read-only Issue Contract evidence audit")
    _add_common(audit_parser)
    audit_parser.add_argument("--issue", type=int, required=True)
    audit_parser.add_argument(
        "--search-term",
        action="append",
        default=[],
        help="multilingual duplicate search term supplied by the Skill; repeatable",
    )

    labels_parser = sub.add_parser("labels", help="preview or explicitly create Compatible-tier labels")
    _add_common(labels_parser)
    labels_parser.add_argument("action", nargs="?", default="preview", choices=["preview", "ensure"])
    labels_parser.add_argument("--authorize", action="store_true", help="explicitly authorize missing-label creation")
    labels_parser.add_argument(
        "--accept-existing-definitions",
        action="store_true",
        help="preserve existing semantically different label definitions after explicit review",
    )

    issue_parser = sub.add_parser("issue", help="explicitly create or update one issue")
    _add_common(issue_parser)
    issue_parser.add_argument("action", choices=["create", "update"])
    issue_parser.add_argument("--issue", type=int, help="issue number for update")
    issue_parser.add_argument("--title")
    issue_parser.add_argument("--body")
    issue_parser.add_argument("--body-file")
    issue_parser.add_argument("--snapshot", help="replacement text for only the Current snapshot section")
    issue_parser.add_argument("--snapshot-file")
    issue_parser.add_argument("--type", dest="issue_type", help="native issue type")
    issue_parser.add_argument("--status", help="canonical lifecycle status")
    issue_parser.add_argument("--risk", help="canonical risk value: Lightweight, Standard, High-risk")
    issue_parser.add_argument("--label", action="append", default=[], help="create: label to apply")
    issue_parser.add_argument("--add-label", action="append", default=[], help="update: label to add")
    issue_parser.add_argument("--remove-label", action="append", default=[], help="update: label to remove")
    issue_parser.add_argument("--owner", help="single execution owner login")
    issue_parser.add_argument("--take-ownership", action="store_true", help="update: replace an existing owner")
    issue_parser.add_argument("--parent", type=int, help="create: parent issue number")
    issue_parser.add_argument("--duplicate-of", type=int, help="update: duplicate issue number")
    issue_parser.add_argument("--add-blocked-by", type=int, action="append", default=[])
    issue_parser.add_argument("--remove-blocked-by", type=int, action="append", default=[])
    issue_parser.add_argument("--add-sub-issue", type=int, action="append", default=[])
    issue_parser.add_argument("--remove-sub-issue", type=int, action="append", default=[])
    issue_parser.add_argument("--expect-updated-at", help="update: refuse if the issue updated_at differs")
    issue_parser.add_argument("--expect-body-sha256", help="update: refuse if the body hash differs")
    issue_parser.add_argument("--search-term", action="append", default=[], help="create: duplicate search term")
    issue_parser.add_argument(
        "--allow-duplicate-candidates",
        action="store_true",
        help="create: acknowledge known duplicate candidates after review",
    )
    issue_parser.add_argument("--authorize", action="store_true", help="explicitly authorize this write")

    return parser


def _require_config(path: Any):
    result = load_config(path)
    if not result.valid:
        raise DevflowError(
            CONFIG_INVALID,
            "configuration is invalid",
            {"path": result.path, "errors": result.errors, "warnings": result.warnings},
        )
    return result


def _emit(data: dict[str, Any], as_json: bool, human: str) -> None:
    if as_json:
        print(json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False))
    else:
        print(human)


def _human_config(result: Any) -> str:
    lines = ["config: %s" % result.path, "policy mode: %s" % result.policy_mode, "valid: %s" % ("yes" if result.valid else "no")]
    if result.errors:
        lines.append("errors:")
        lines.extend("  - %s" % error for error in result.errors)
    if result.warnings:
        lines.append("warnings:")
        lines.extend("  - %s" % warning for warning in result.warnings)
    if result.effective:
        lines.append("repository: %s (%s)" % (result.effective["repository"]["full_name"], result.effective["repository"]["id"]))
        lines.append("lifecycle authority: %s" % result.effective["lifecycle_authority"])
        lines.append("classification: %s" % result.effective["classification"]["mode"])
        lines.append("board tier: %s" % result.effective["board"]["tier"])
    return "\n".join(lines)


def _human_identity(identity: Any) -> str:
    lines = [
        "target: %s (%s)" % (identity.target.full_name, identity.target.source),
        "repository id: %s" % identity.repository["id"],
        "origin: %s" % (identity.origin.full_name if identity.origin else "none"),
        "upstream: %s" % (identity.upstream.full_name if identity.upstream else "none"),
        "fork: %s" % ("yes" if identity.fork else "no"),
        "policy match: %s" % ("yes" if identity.policy_match else "no"),
    ]
    for warning in identity.warnings:
        lines.append("warning: %s" % warning)
    return "\n".join(lines)


def _human_capabilities(report: dict[str, Any]) -> str:
    lines = [
        "repository: %s" % report["repository"]["full_name"],
        "policy mode: %s" % report["policy_mode"],
        "lifecycle authority: %s" % report["authority"]["lifecycle"],
        "classification: %s" % report["authority"]["classification"],
        "board tier: %s" % report["authority"]["board_tier"],
        "auth: %s (%s)" % (report["auth"]["method"], report["auth"]["actor"]),
    ]
    for name, feature in report["features"].items():
        suffix = "" if feature.get("complete", True) else " [incomplete]"
        lines.append("feature %s: %s%s" % (name, feature["state"], suffix))
    levels = report["board_levels"]
    lines.append(
        "board levels: lifecycle=%s task_list=%s board=%s verified=%s"
        % (levels["lifecycle_available"], levels["task_list_available"], levels["board_available"], levels["board_verified"])
    )
    for warning in report["warnings"]:
        lines.append("warning: %s" % warning)
    return "\n".join(lines)


def _human_status(report: dict[str, Any]) -> str:
    issue = report["issue"]
    lines = [
        "issue #%s: %s" % (issue["number"], issue["title"]),
        "issue state: %s" % issue["issue_state"],
        "lifecycle: %s (%s)" % (issue["lifecycle"]["state"], issue["lifecycle"]["authority"]),
        "type: %s" % issue["type"]["value"],
        "risk: %s (%s)" % (issue["risk"]["value"], issue["risk"]["state"]),
        "dependencies: %s" % issue["dependencies"]["state"],
        "sub-issues: %s" % issue["sub_issues"]["state"],
        "PR association: %s" % report["signals"]["pr_association_state"],
        "facts: pr_ready=%s ci_green=%s pr_merged=%s review_approval=%s"
        % (
            report["signals"]["pr_ready_state"],
            report["signals"]["ci_green_state"],
            report["signals"]["pr_merged_state"],
            report["signals"]["review_approval_state"],
        ),
    ]
    if report["signals"]["unknown_facts"]:
        lines.append("unknown facts: %s" % ", ".join(report["signals"]["unknown_facts"]))
    for warning in report["warnings"]:
        lines.append("warning: %s" % warning)
    return "\n".join(lines)


def _human_project_status(report: dict[str, Any]) -> str:
    lines = [
        "project: %s" % report["repository"]["full_name"],
        "policy mode: %s" % report["policy_mode"],
        "open issues: %s" % len(report["open_issues"]),
        "open PRs: %s" % len(report["open_prs"]),
        "lifecycle groups: %s" % report["lifecycle_groups"],
        "classification: %s" % report["classification_counts"],
        "blockers: %s" % report["blockers"]["state"],
    ]
    if report["signals"]["unknowns"]:
        lines.append("unknowns: %s" % ", ".join(report["signals"]["unknowns"]))
    for warning in report["warnings"]:
        lines.append("warning: %s" % warning)
    return "\n".join(lines)


def _human_audit(report: dict[str, Any]) -> str:
    lines = [
        "issue #%s: %s" % (report["issue"]["number"], report["issue"]["title"]),
        "semantic verdict: %s" % report["semantic_verdict"],
        "headings: %s" % (", ".join(report["contract_structure"]["headings"]) or "none"),
        "unknown facts: %s" % (", ".join(report["readiness_evidence"]["unknown_facts"]) or "none"),
        "duplicate candidates: %s" % report["readiness_evidence"]["duplicate_candidates"]["state"],
    ]
    for warning in report["warnings"]:
        lines.append("warning: %s" % warning)
    return "\n".join(lines)


def _human_label_preview(report: dict[str, Any]) -> str:
    if not report["applicable"]:
        return "label preview: not applicable\nreason: %s" % report["reason"]
    lines = ["label preview: %s" % report["repository"]["full_name"]]
    for item in report["items"]:
        lines.append(
            "%s %s (%s)"
            % (item["state"], item["name"], item.get("action", ""))
        )
        if item.get("definition_differs"):
            lines.append("  existing definition differs; it will be preserved")
    for warning in report["warnings"]:
        lines.append("warning: %s" % warning)
    return "\n".join(lines)


def _human_write(report: dict[str, Any]) -> str:
    lines = [
        "operation: %s" % report["operation"],
        "outcome: %s" % report["outcome"],
        "verified: %s" % (", ".join(report["verified"]) or "none"),
        "unverified: %s" % (", ".join(report["unverified"]) or "none"),
        "failed: %s" % (", ".join(report["failed"]) or "none"),
        "not attempted: %s" % (", ".join(report.get("not_attempted", [])) or "none"),
    ]
    satisfied = report.get("evidence", {}).get("already_satisfied") or []
    if satisfied:
        lines.append(
            "already satisfied: %s"
            % ", ".join(item["operation"] for item in satisfied)
        )
    if report.get("reconciliation"):
        reconciliation = report["reconciliation"]
        lines.append(
            "reconciliation: %s%s"
            % (
                reconciliation.get("state"),
                " (issue #%s)" % reconciliation["issue_number"]
                if reconciliation.get("issue_number")
                else "",
            )
        )
    for warning in report["warnings"]:
        lines.append("warning: %s" % warning)
    return "\n".join(lines)


def _write_exit_code(report: dict[str, Any]) -> int:
    return {
        "confirmed_success": 0,
        "confirmed_failure": 6,
        "partial_success": 4,
        "unknown": 5,
    }.get(report.get("outcome"), 5)


def _read_text_option(direct: str | None, file_path: str | None, label: str) -> str | None:
    if direct is not None and file_path is not None:
        raise DevflowError(
            POLICY_REFUSED,
            "%s and %s-file are mutually exclusive" % (label, label),
            {"reason": "ambiguous_input"},
        )
    if file_path is None:
        return direct
    try:
        return Path(file_path).read_text(encoding="utf-8")
    except OSError as exc:
        raise DevflowError(
            POLICY_REFUSED,
            "cannot read --%s-file" % label,
            {"path": file_path, "reason": type(exc).__name__},
        ) from exc


def _issue_request(args: argparse.Namespace) -> tuple[str, Any]:
    body = _read_text_option(args.body, args.body_file, "body")
    snapshot = _read_text_option(args.snapshot, args.snapshot_file, "snapshot")
    if args.action == "create":
        forbidden = [
            args.issue is not None,
            args.add_label,
            args.remove_label,
            args.take_ownership,
            args.duplicate_of is not None,
            args.add_blocked_by,
            args.remove_blocked_by,
            args.add_sub_issue,
            args.remove_sub_issue,
            args.expect_updated_at is not None,
            args.expect_body_sha256 is not None,
            snapshot is not None,
        ]
        if any(forbidden):
            raise DevflowError(
                POLICY_REFUSED,
                "create received options that are valid only for update",
                {"reason": "invalid_option_combination"},
            )
        if body is None:
            raise DevflowError(
                POLICY_REFUSED,
                "create requires --body or --body-file",
                {"reason": "body_required"},
            )
        if not (args.title or "").strip():
            raise DevflowError(
                POLICY_REFUSED,
                "create requires a non-empty --title",
                {"reason": "title_required"},
            )
        return "create", CreateRequest(
            title=args.title or "",
            body=body,
            issue_type=args.issue_type,
            status=args.status,
            risk=args.risk,
            labels=list(args.label),
            owner=args.owner,
            parent=args.parent,
            search_terms=list(args.search_term),
            allow_duplicate_candidates=args.allow_duplicate_candidates,
            authorized=args.authorize,
        )
    if args.issue is None:
        raise DevflowError(POLICY_REFUSED, "update requires --issue", {"reason": "issue_required"})
    if body is not None and snapshot is not None:
        raise DevflowError(
            POLICY_REFUSED,
            "--body/--body-file and --snapshot/--snapshot-file are mutually exclusive",
            {"reason": "ambiguous_body_update"},
        )
    if args.label or args.parent is not None or args.search_term or args.allow_duplicate_candidates:
        raise DevflowError(
            POLICY_REFUSED,
            "update received options that are valid only for create",
            {"reason": "invalid_option_combination"},
        )
    return "update", UpdateRequest(
        issue_number=args.issue,
        title=args.title,
        body=body,
        snapshot=snapshot,
        issue_type=args.issue_type,
        status=args.status,
        risk=args.risk,
        add_labels=list(args.add_label),
        remove_labels=list(args.remove_label),
        owner=args.owner,
        take_ownership=args.take_ownership,
        duplicate_of=args.duplicate_of,
        add_blocked_by=list(args.add_blocked_by),
        remove_blocked_by=list(args.remove_blocked_by),
        add_sub_issues=list(args.add_sub_issue),
        remove_sub_issues=list(args.remove_sub_issue),
        expect_updated_at=args.expect_updated_at,
        expect_body_sha256=args.expect_body_sha256,
        authorized=args.authorize,
    )


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    config_path = config_path_for_root(args.repo_root, args.config)
    try:
        if args.command == "config":
            result = load_config(config_path)
            _emit(result.to_dict(), args.json, _human_config(result))
            return 0 if result.valid else 2

        if args.command == "identity":
            config = load_config(config_path)
            transport = GhTransport()
            identity = resolve_identity(transport, config, args.repo_root, args.repo)
            _emit(identity.to_dict(), args.json, _human_identity(identity))
            return 0

        if args.command in {"labels", "issue"}:
            if args.no_policy:
                raise DevflowError(
                    POLICY_REFUSED,
                    "writes require a project policy; raw-facts mode is read-only",
                    {"reason": "raw_mode_read_only"},
                )
            config = _require_config(config_path)
            transport = GhTransport()
            identity = resolve_identity(transport, config, args.repo_root, args.repo)
            if not identity.policy_match:
                raise DevflowError(
                    IDENTITY_MISMATCH,
                    "target repository does not match configured project policy",
                    identity.policy_mismatch or {},
                )
            if args.command == "labels":
                if args.action == "preview":
                    result = preview_labels(transport, identity, config)
                    _emit(result, args.json, _human_label_preview(result))
                    return 0
                result = ensure_labels(
                    transport,
                    identity,
                    config,
                    args.authorize,
                    accept_existing_definitions=args.accept_existing_definitions,
                )
                _emit(result, args.json, _human_write(result))
                return _write_exit_code(result)
            action, request = _issue_request(args)
            if action == "create":
                result = create_issue(transport, identity, config, request)
            else:
                result = update_issue(transport, identity, config, request)
            _emit(result, args.json, _human_write(result))
            return _write_exit_code(result)

        loaded = load_config(config_path)
        config = no_policy_config(str(config_path)) if args.no_policy else _require_config(config_path)
        transport = GhTransport()
        identity_config = loaded if args.no_policy else config
        identity = resolve_identity(transport, identity_config, args.repo_root, args.repo)
        if not args.no_policy and not identity.policy_match:
            raise DevflowError(
                IDENTITY_MISMATCH,
                "target repository does not match configured project policy; provide a matching config or use --no-policy for raw facts",
                identity.policy_mismatch or {},
            )

        if args.command == "capabilities":
            report = discover_capabilities(transport, identity, config, sample_issue=args.sample_issue)
            _emit({"ok": True, "command": "capabilities", **report}, args.json, _human_capabilities(report))
            return 0
        if args.command == "status":
            if args.issue is None:
                report = build_project_status(transport, identity, config)
                _emit(report, args.json, _human_project_status(report))
            else:
                report = build_status(transport, identity, config, args.issue)
                _emit(report, args.json, _human_status(report))
            return 0
        if args.command == "audit":
            report = build_audit(
                transport,
                identity,
                config,
                args.issue,
                search_terms=args.search_term,
            )
            _emit(report, args.json, _human_audit(report))
            return 0
        raise DevflowError("USAGE", "unknown command", {"command": args.command})
    except DevflowError as exc:
        if getattr(args, "json", False):
            print(json.dumps({"ok": False, "error": exc.to_dict()}, indent=2, sort_keys=True))
        else:
            print("error [%s]: %s" % (exc.code, exc.message), file=sys.stderr)
        return 2 if exc.code in {CONFIG_INVALID, CONFIG_MISSING, TARGET_REQUIRED} else 3
    except Exception as exc:  # keep a stable CLI failure without exposing internals
        if getattr(args, "json", False):
            print(json.dumps({"ok": False, "error": {"code": "INTERNAL_ERROR", "message": type(exc).__name__, "detail": {}}}, indent=2, sort_keys=True))
        else:
            print("error [INTERNAL_ERROR]: %s" % type(exc).__name__, file=sys.stderr)
        return 1
