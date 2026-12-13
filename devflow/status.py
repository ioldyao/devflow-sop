"""Read-only status and fact reporting for one issue."""

from __future__ import annotations

from typing import Any

from .capabilities import discover_capabilities
from .config import ConfigResult
from .errors import DevflowError
from .identity import IdentityResult
from .normalize import normalize_issue
from .transport import Paginated, Transport


def _fetch(transport: Transport, path: str, params: dict[str, Any] | None = None) -> tuple[Any, DevflowError | None]:
    try:
        return transport.rest_get(path, params), None
    except DevflowError as exc:
        return None, exc


def _fetch_list(
    transport: Transport,
    path: str,
    params: dict[str, Any] | None = None,
    max_pages: int = 5,
    per_page: int = 100,
) -> tuple[Paginated | None, DevflowError | None]:
    try:
        return transport.rest_list(path, params, max_pages=max_pages, per_page=per_page), None
    except DevflowError as exc:
        return None, exc


def _linked_pr_numbers(timeline: list[Any]) -> list[int]:
    numbers: list[int] = []
    for event in timeline:
        if not isinstance(event, dict) or event.get("event") != "cross-referenced":
            continue
        source = event.get("source") or {}
        issue = source.get("issue") if isinstance(source, dict) else None
        if not isinstance(issue, dict) or issue.get("pull_request") is None:
            continue
        number = issue.get("number")
        if isinstance(number, int) and number not in numbers:
            numbers.append(number)
    return numbers


def _checks_state(data: Any, error: DevflowError | None) -> dict[str, Any]:
    if error is not None:
        return {"state": "unknown", "value": None, "error": error.to_dict()}
    if not isinstance(data, dict):
        return {"state": "unknown", "value": None, "error": {"code": "PARSE_ERROR", "message": "check runs response invalid"}}
    runs = data.get("check_runs")
    if not isinstance(runs, list):
        return {"state": "unknown", "value": None, "error": {"code": "PARSE_ERROR", "message": "check_runs missing"}}
    if not runs:
        return {"state": "none", "value": None, "evidence": "no check runs"}
    conclusions = [run.get("conclusion") for run in runs if isinstance(run, dict)]
    statuses = [run.get("status") for run in runs if isinstance(run, dict)]
    if any(status in {"queued", "in_progress", "pending", "requested", "waiting"} for status in statuses):
        return {"state": "pending", "value": None, "evidence": "checks are still running"}
    if conclusions and all(conclusion == "success" for conclusion in conclusions):
        return {"state": "known", "value": True, "evidence": "%d successful check run(s)" % len(conclusions)}
    failing = [conclusion for conclusion in conclusions if conclusion in {"failure", "cancelled", "timed_out", "action_required"}]
    if failing:
        return {"state": "known", "value": False, "evidence": "failing: %s" % ", ".join(sorted(set(failing)))}
    return {"state": "known", "value": False, "evidence": "not all checks succeeded"}


def _reviews_state(data: Any, error: DevflowError | None) -> dict[str, Any]:
    if error is not None:
        return {"state": "unknown", "approved": None, "changes_requested": None, "error": error.to_dict()}
    if not isinstance(data, list):
        return {"state": "unknown", "approved": None, "changes_requested": None, "error": {"code": "PARSE_ERROR", "message": "reviews response invalid"}}
    approved = any(isinstance(review, dict) and review.get("state") == "APPROVED" for review in data)
    changes_requested = any(isinstance(review, dict) and review.get("state") == "CHANGES_REQUESTED" for review in data)
    return {
        "state": "known",
        "approved": approved,
        "changes_requested": changes_requested,
        "count": len(data),
    }


def _pr_facts(
    transport: Transport,
    full_name: str,
    timeline: Paginated | None,
    timeline_error: DevflowError | None,
) -> dict[str, Any]:
    if timeline_error is not None:
        return {
            "state": "unknown",
            "prs": [],
            "pr_ready": {"state": "unknown", "value": None},
            "ci_green": {"state": "unknown", "value": None},
            "pr_merged": {"state": "unknown", "value": None},
            "review_approval": {"state": "unknown", "value": None},
            "error": timeline_error.to_dict(),
        }
    timeline_complete = bool(timeline and timeline.complete and not timeline.truncated)
    numbers = _linked_pr_numbers(timeline.items if timeline else [])
    prs: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    for number in numbers[:10]:
        pull, pull_error = _fetch(transport, "/repos/%s/pulls/%d" % (full_name, number))
        if pull_error is not None or not isinstance(pull, dict):
            errors.append({"number": number, "error": (pull_error.to_dict() if pull_error else {"code": "PARSE_ERROR", "message": "pull response invalid"})})
            prs.append({"number": number, "state": "unknown", "checks": {"state": "unknown", "value": None}, "reviews": {"state": "unknown"}})
            continue
        head = pull.get("head") or {}
        sha = head.get("sha") if isinstance(head, dict) else None
        checks = {"state": "unknown", "value": None}
        reviews = {"state": "unknown", "approved": None, "changes_requested": None}
        if sha:
            checks_data, checks_error = _fetch(transport, "/repos/%s/commits/%s/check-runs" % (full_name, sha))
            checks = _checks_state(checks_data, checks_error)
            if checks_error:
                errors.append({"number": number, "error": checks_error.to_dict()})
        reviews_data, reviews_error = _fetch(transport, "/repos/%s/pulls/%d/reviews" % (full_name, number))
        reviews = _reviews_state(reviews_data, reviews_error)
        if reviews_error:
            errors.append({"number": number, "error": reviews_error.to_dict()})
        prs.append(
            {
                "number": number,
                "title": pull.get("title"),
                "url": pull.get("html_url"),
                "state": pull.get("state"),
                "draft": pull.get("draft"),
                "merged_at": pull.get("merged_at"),
                "head_sha": sha,
                "checks": checks,
                "reviews": reviews,
            }
        )

    if not timeline_complete:
        ready = {"state": "unknown", "value": None, "evidence": "timeline incomplete or unavailable"}
        ci = {"state": "unknown", "value": None, "evidence": "timeline incomplete or unavailable"}
        merged = {"state": "unknown", "value": None, "evidence": "timeline incomplete or unavailable"}
        approval = {"state": "unknown", "value": None, "evidence": "timeline incomplete or unavailable"}
    elif not prs:
        ready = {"state": "known", "value": False, "evidence": "no linked pull requests"}
        ci = {"state": "none", "value": None, "evidence": "no linked pull requests"}
        merged = {"state": "known", "value": False, "evidence": "no linked pull requests"}
        approval = {"state": "known", "value": False, "evidence": "no linked pull requests"}
    else:
        open_ready = any(pr.get("state") == "open" and pr.get("draft") is False for pr in prs)
        if any(pr.get("state") == "unknown" for pr in prs):
            ready = {"state": "unknown", "value": None, "evidence": "some pull request details are unavailable"}
        else:
            ready = {"state": "known", "value": open_ready, "evidence": "linked pull requests"}
        check_values = [pr.get("checks", {}).get("value") for pr in prs]
        check_states = [pr.get("checks", {}).get("state") for pr in prs]
        if any(state == "unknown" for state in check_states):
            ci = {"state": "unknown", "value": None, "evidence": "some check runs are unavailable"}
        elif any(state == "pending" for state in check_states):
            ci = {"state": "pending", "value": None, "evidence": "some check runs are pending"}
        elif any(value is False for value in check_values if value is not None):
            ci = {"state": "known", "value": False, "evidence": "a linked pull request has failing checks"}
        elif all(state == "none" for state in check_states):
            ci = {"state": "none", "value": None, "evidence": "no check runs on linked pull requests"}
        elif check_values and all(value is True for value in check_values):
            ci = {"state": "known", "value": True, "evidence": "all linked pull request checks succeeded"}
        else:
            ci = {"state": "unknown", "value": None, "evidence": "no conclusive check state"}
        merged = {"state": "known", "value": any(pr.get("merged_at") for pr in prs), "evidence": "linked pull requests"}
        review_states = [pr.get("reviews", {}).get("state") for pr in prs]
        if any(state == "unknown" for state in review_states):
            approval = {"state": "unknown", "value": None, "evidence": "some reviews are unavailable"}
        else:
            approved = any(pr.get("reviews", {}).get("approved") is True for pr in prs)
            approval = {"state": "known", "value": approved, "evidence": "linked pull request reviews"}

    return {
        "state": "known" if timeline_complete else "unknown",
        "timeline_pages": timeline.pages if timeline else 0,
        "timeline_complete": timeline_complete,
        "prs": prs,
        "pr_ready": ready,
        "ci_green": ci,
        "pr_merged": merged,
        "review_approval": approval,
        "errors": errors,
    }


def build_status(
    transport: Transport,
    identity: IdentityResult,
    config: ConfigResult,
    issue_number: int,
    capabilities: dict[str, Any] | None = None,
    include_body: bool = False,
) -> dict[str, Any]:
    full_name = identity.repository["full_name"]
    issue, issue_error = _fetch(transport, "/repos/%s/issues/%d" % (full_name, issue_number))
    if issue_error is not None or not isinstance(issue, dict):
        if issue_error is not None:
            raise issue_error
        raise DevflowError("PARSE_ERROR", "issue response invalid", {"issue": issue_number})

    field_values, field_error = _fetch(transport, "/repos/%s/issues/%d/issue-field-values" % (full_name, issue_number))
    blocked_by, blocked_error = _fetch(transport, "/repos/%s/issues/%d/dependencies/blocked_by" % (full_name, issue_number))
    blocking, blocking_error = _fetch(transport, "/repos/%s/issues/%d/dependencies/blocking" % (full_name, issue_number))
    sub_issues, sub_error = _fetch(transport, "/repos/%s/issues/%d/sub_issues" % (full_name, issue_number))
    timeline, timeline_error = _fetch_list(transport, "/repos/%s/issues/%d/timeline" % (full_name, issue_number), max_pages=5)

    dependencies_error = blocked_error or blocking_error
    normalized = normalize_issue(
        issue,
        config,
        field_values=field_values,
        field_error=field_error,
        blocked_by=blocked_by,
        blocking=blocking,
        dependencies_error=dependencies_error,
        sub_issues=sub_issues,
        sub_issues_error=sub_error,
    )
    if include_body:
        normalized["body"] = issue.get("body") or ""

    facts = _pr_facts(transport, full_name, timeline, timeline_error)
    facts["issue_status"] = normalized["lifecycle"]["state"]
    facts["validation_evidence"] = {
        "state": "not_evaluated",
        "value": None,
        "evidence": "validation evidence is not derivable from GitHub facts alone",
    }

    if capabilities is None:
        capabilities = discover_capabilities(transport, identity, config, sample_issue=issue_number)

    warnings = list(identity.warnings)
    warnings.extend(capabilities.get("warnings", []))
    warnings.extend(normalized.get("warnings", []))
    for error in facts.get("errors", []):
        warnings.append("pull request %s: %s" % (error.get("number"), (error.get("error") or {}).get("code", "unknown")))
    if field_error is not None:
        warnings.append("issue field values unavailable: %s" % field_error.code)
    if sub_error is not None:
        warnings.append("sub-issues unavailable: %s" % sub_error.code)
    if dependencies_error is not None:
        warnings.append("dependencies unavailable: %s" % dependencies_error.code)

    unknown_facts = list(normalized["unknown_facts"])
    if facts.get("state") == "unknown":
        unknown_facts.append("pull_request_facts")
    if facts.get("ci_green", {}).get("state") == "unknown":
        unknown_facts.append("ci_green")
    if facts.get("review_approval", {}).get("state") == "unknown":
        unknown_facts.append("review_approval")

    open_blockers = [
        issue_summary for issue_summary in normalized["dependencies"].get("blocked_by", [])
        if issue_summary.get("state") == "open"
    ]
    signals = {
        "authority_mismatch": capabilities.get("authority_mismatch", False),
        "unknown_facts": sorted(set(unknown_facts)),
        "open_blockers": open_blockers,
        "has_linked_prs": bool(facts.get("prs")),
        "pr_ready": facts.get("pr_ready", {}).get("value"),
        "pr_ready_state": facts.get("pr_ready", {}).get("state"),
        "ci_green": facts.get("ci_green", {}).get("value"),
        "ci_green_state": facts.get("ci_green", {}).get("state"),
        "pr_merged": facts.get("pr_merged", {}).get("value"),
        "pr_merged_state": facts.get("pr_merged", {}).get("state"),
        "review_approval": facts.get("review_approval", {}).get("value"),
        "review_approval_state": facts.get("review_approval", {}).get("state"),
    }

    return {
        "ok": True,
        "command": "status",
        "repository": identity.repository,
        "authority": {
            "lifecycle": config.effective["lifecycle_authority"] if config.valid and config.effective else None,
            "classification": config.effective["classification"]["mode"] if config.valid and config.effective else None,
            "board_tier": config.effective["board"]["tier"] if config.valid and config.effective else None,
        },
        "issue": normalized,
        "capabilities": capabilities,
        "facts": facts,
        "signals": signals,
        "warnings": warnings,
    }
