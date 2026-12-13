"""Small explicit CLI for the read-only Slice A tools.

No plugin system, no command framework, and no write subcommands.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from .audit import build_audit
from .capabilities import discover_capabilities
from .config import DEFAULT_CONFIG_PATH, load_config
from .errors import CONFIG_INVALID, CONFIG_MISSING, TARGET_REQUIRED, DevflowError
from .identity import resolve_identity
from .status import build_status
from .transport import GhTransport


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--config", default=str(DEFAULT_CONFIG_PATH), help="project config path")
    parser.add_argument("--repo", help="explicit target as owner/name")
    parser.add_argument("--repo-root", default=".", help="local git worktree")
    parser.add_argument("--json", action="store_true", help="emit JSON")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="devflow", description="read-only devflow Slice A tools")
    parser.add_argument("--version", action="version", version="devflow Slice A")
    sub = parser.add_subparsers(dest="command", required=True)

    config_parser = sub.add_parser("config", help="load and validate project configuration")
    _add_common(config_parser)
    config_parser.add_argument("action", nargs="?", default="validate", choices=["validate"])

    identity_parser = sub.add_parser("identity", help="resolve current and target repository identity")
    _add_common(identity_parser)

    capabilities_parser = sub.add_parser("capabilities", help="read-only capability discovery")
    _add_common(capabilities_parser)
    capabilities_parser.add_argument("--sample-issue", type=int, help="issue number for sub-issue/dependency probes")

    status_parser = sub.add_parser("status", help="read-only issue status and facts")
    _add_common(status_parser)
    status_parser.add_argument("--issue", type=int, required=True)

    audit_parser = sub.add_parser("audit", help="read-only Issue Contract evidence audit")
    _add_common(audit_parser)
    audit_parser.add_argument("--issue", type=int, required=True)

    return parser


def _require_config(path: str):
    result = load_config(path)
    if not result.valid:
        raise DevflowError(CONFIG_INVALID, "configuration is invalid", {"path": result.path, "errors": result.errors, "warnings": result.warnings})
    return result


def _emit(data: dict[str, Any], as_json: bool, human: str) -> None:
    if as_json:
        print(json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False))
    else:
        print(human)


def _human_config(result: Any) -> str:
    lines = ["config: %s" % result.path]
    lines.append("valid: %s" % ("yes" if result.valid else "no"))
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
    ]
    for warning in identity.warnings:
        lines.append("warning: %s" % warning)
    return "\n".join(lines)


def _human_capabilities(report: dict[str, Any]) -> str:
    lines = [
        "repository: %s" % report["repository"]["full_name"],
        "lifecycle authority: %s" % report["authority"]["lifecycle"],
        "classification: %s" % report["authority"]["classification"],
        "board tier: %s" % report["authority"]["board_tier"],
        "auth: %s (%s)" % (report["auth"]["method"], report["auth"]["actor"]),
    ]
    for name, feature in report["features"].items():
        lines.append("feature %s: %s" % (name, feature["state"]))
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


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "config":
            result = load_config(args.config)
            _emit(result.to_dict(), args.json, _human_config(result))
            return 0 if result.valid else 2

        config = load_config(args.config)
        transport = GhTransport()
        identity = resolve_identity(transport, config, args.repo_root, args.repo)

        if args.command == "identity":
            _emit(identity.to_dict(), args.json, _human_identity(identity))
            return 0

        config = _require_config(args.config)
        if args.command == "capabilities":
            report = discover_capabilities(transport, identity, config, sample_issue=args.sample_issue)
            _emit({"ok": True, "command": "capabilities", **report}, args.json, _human_capabilities(report))
            return 0
        if args.command == "status":
            report = build_status(transport, identity, config, args.issue)
            _emit(report, args.json, _human_status(report))
            return 0
        if args.command == "audit":
            report = build_audit(transport, identity, config, args.issue)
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
