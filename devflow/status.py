"""Read-only status, project overview, PR/CI/review facts.

Every list read carries a completeness flag. Incomplete data is never promoted
to a complete CI, review, dependency, or sub-issue fact.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

from .capabilities import discover_capabilities
from .config import ConfigResult
from .errors import PARSE_ERROR, DevflowError
from .identity import IdentityResult
from .lifecycle import body_sha256, parse_snapshot_section
from .normalize import RISK_LABELS, label_names, normalize_issue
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


def _fetch_object_pages(
    transport: Transport,
    path: str,
    items_key: str,
    max_pages: int = 5,
    per_page: int = 100,
) -> dict[str, Any]:
    items: list[Any] = []
    pages = 0
    total_count: int | None = None
    complete = False
    truncated = False
    error: DevflowError | None = None
    for page in range(1, max_pages + 1):
        data, fetch_error = _fetch(transport, path, {"page": page, "per_page": per_page})
        if fetch_error is not None:
            error = fetch_error
            break
        if not isinstance(data, dict):
            error = DevflowError(PARSE_ERROR, "paginated object response is not an object", {"path": path, "page": page})
            break
        if total_count is None and isinstance(data.get("total_count"), int):
            total_count = data["total_count"]
        batch = data.get(items_key)
        if not isinstance(batch, list):
            error = DevflowError(PARSE_ERROR, "paginated object items missing", {"path": path, "page": page})
            break
        items.extend(batch)
        pages = page
        if total_count is not None and len(items) >= total_count:
            complete = True
            break
        if len(batch) < per_page:
            if total_count is None or len(items) >= total_count:
                complete = True
            else:
                truncated = True
            break
        if page == max_pages:
            truncated = True
    if error is not None:
        complete = False
    return {
        "items": items,
        "pages": pages,
        "total_count": total_count,
        "observed": len(items),
        "complete": complete,
        "truncated": truncated,
        "error": error.to_dict() if error else None,
    }


def _fetch_commit_status(transport: Transport, full_name: str, sha: str) -> dict[str, Any]:
    data, error = _fetch(transport, "/repos/%s/commits/%s/status" % (full_name, sha), {"per_page": 100})
    if error is not None:
        return {"state": "unknown", "contexts": [], "complete": False, "truncated": False, "error": error.to_dict()}
    if not isinstance(data, dict):
        return {"state": "unknown", "contexts": [], "complete": False, "truncated": False, "error": {"code": "PARSE_ERROR", "message": "commit status response invalid"}}
    statuses = data.get("statuses") if isinstance(data.get("statuses"), list) else []
    total_count = data.get("total_count")
    complete = not isinstance(total_count, int) or len(statuses) >= total_count
    return {
        "state": data.get("state") or "none",
        "contexts": [
            {
                "context": entry.get("context"),
                "state": entry.get("state"),
                "description": entry.get("description"),
                "target_url": entry.get("target_url"),
            }
            for entry in statuses
            if isinstance(entry, dict)
        ],
        "observed": len(statuses),
        "total_count": total_count if isinstance(total_count, int) else None,
        "complete": complete,
        "truncated": not complete,
        "error": None,
    }


def _checks_state(collection: dict[str, Any], sha: str | None) -> dict[str, Any]:
    if collection.get("error"):
        return {
            "state": "unknown",
            "value": None,
            "sha": sha,
            "observed": collection.get("observed", 0),
            "total_count": collection.get("total_count"),
            "complete": False,
            "truncated": collection.get("truncated", False),
            "error": collection["error"],
        }
    runs = [run for run in collection.get("items", []) if isinstance(run, dict)]
    base = {
        "sha": sha,
        "observed": len(runs),
        "total_count": collection.get("total_count"),
        "pages": collection.get("pages", 0),
        "complete": bool(collection.get("complete")),
        "truncated": bool(collection.get("truncated")),
    }
    if not collection.get("complete"):
        return {"state": "unknown", "value": None, **base, "evidence": "check-run collection incomplete"}
    if not runs:
        return {"state": "none", "value": None, **base, "evidence": "no check runs"}
    statuses = [run.get("status") for run in runs]
    conclusions = [run.get("conclusion") for run in runs]
    if any(status in {"queued", "in_progress", "pending", "requested", "waiting"} for status in statuses):
        return {"state": "pending", "value": None, **base, "evidence": "checks are still running"}
    if all(conclusion == "success" for conclusion in conclusions):
        return {"state": "known", "value": True, **base, "evidence": "%d successful check run(s)" % len(conclusions)}
    failing = [conclusion for conclusion in conclusions if conclusion in {"failure", "cancelled", "timed_out", "action_required"}]
    if failing:
        return {"state": "known", "value": False, **base, "evidence": "failing: %s" % ", ".join(sorted(set(failing)))}
    return {"state": "known", "value": False, **base, "evidence": "not all check runs succeeded"}


def _commit_status_state(status: dict[str, Any]) -> dict[str, Any]:
    if status.get("error"):
        return {"state": "unknown", "value": None, "contexts": status.get("contexts", []), "complete": False, "error": status["error"]}
    if not status.get("complete"):
        return {"state": "unknown", "value": None, "contexts": status.get("contexts", []), "complete": False, "evidence": "commit status collection incomplete"}
    state = status.get("state")
    contexts = status.get("contexts", [])
    if not contexts:
        return {"state": "none", "value": None, "contexts": [], "complete": True}
    if state == "success":
        return {"state": "known", "value": True, "contexts": contexts, "complete": True}
    if state == "failure" or state == "error":
        return {"state": "known", "value": False, "contexts": contexts, "complete": True}
    if state == "pending":
        return {"state": "pending", "value": None, "contexts": contexts, "complete": True}
    return {"state": "none", "value": None, "contexts": contexts, "complete": True}


def _repo_from_api_url(url: str | None) -> str | None:
    if not url or "/repos/" not in url:
        return None
    return url.split("/repos/", 1)[1].strip("/") or None


def _repo_from_html_url(url: str | None) -> str | None:
    if not url:
        return None
    parsed = urlparse(url)
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) >= 2:
        return "%s/%s" % (parts[0], parts[1])
    return None


def _timeline_prs(timeline: Paginated | None, timeline_error: DevflowError | None, current_repo: str) -> list[dict[str, Any]]:
    if timeline_error is not None or timeline is None:
        return []
    prs: list[dict[str, Any]] = []
    for event in timeline.items:
        if not isinstance(event, dict) or event.get("event") != "cross-referenced":
            continue
        source = event.get("source") or {}
        issue = source.get("issue") if isinstance(source, dict) else None
        if not isinstance(issue, dict) or issue.get("pull_request") is None:
            continue
        repository = (
            _repo_from_api_url(issue.get("repository_url"))
            or _repo_from_html_url(issue.get("html_url"))
        )
        number = issue.get("number")
        if repository is None or not isinstance(number, int):
            prs.append(
                {
                    "repository": repository,
                    "number": number,
                    "url": issue.get("html_url"),
                    "association": "unknown",
                    "same_repository": False,
                    "supported": False,
                }
            )
            continue
        prs.append(
            {
                "repository": repository,
                "number": number,
                "url": issue.get("html_url"),
                "association": "cross_reference",
                "same_repository": repository.lower() == current_repo.lower(),
                "supported": repository.lower() == current_repo.lower(),
            }
        )
    return prs


def _closing_prs(result: dict[str, Any] | None, error: DevflowError | None, current_repo: str) -> list[dict[str, Any]]:
    if error is not None or not isinstance(result, dict):
        return []
    nodes = result.get("nodes") or []
    if not nodes:
        return []
    prs: list[dict[str, Any]] = []
    for node in nodes:
        if not isinstance(node, dict):
            continue
        repository = ((node.get("repository") or {}).get("nameWithOwner") if isinstance(node.get("repository"), dict) else None)
        number = node.get("number")
        if repository is None or not isinstance(number, int):
            continue
        same = repository.lower() == current_repo.lower()
        prs.append(
            {
                "repository": repository,
                "number": number,
                "url": node.get("url"),
                "association": "confirmed_delivery",
                "same_repository": same,
                "supported": same,
            }
        )
    return prs


def _merge_pr_associations(timeline_prs: list[dict[str, Any]], closing_prs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: dict[tuple[str, int], dict[str, Any]] = {}
    for pr in timeline_prs + closing_prs:
        repository = pr.get("repository")
        number = pr.get("number")
        if not isinstance(repository, str) or not isinstance(number, int):
            key = ("<unknown>", -1)
        else:
            key = (repository.casefold(), number)
        existing = merged.get(key)
        if existing is None:
            merged[key] = dict(pr)
        elif pr.get("association") == "confirmed_delivery":
            existing.update(pr)
        elif existing.get("association") == "unknown" and pr.get("association") == "cross_reference":
            existing.update(pr)
    return list(merged.values())


def _reviews_state(
    reviews: Paginated | None,
    error: DevflowError | None,
    head_sha: str | None,
    native_decision: str | None = None,
    native_error: DevflowError | None = None,
) -> dict[str, Any]:
    native = {
        "state": "unknown" if native_error is not None else "known",
        "value": native_decision,
        "error": native_error.to_dict() if native_error else None,
    }
    if error is not None:
        return {
            "state": "unknown",
            "approved": None,
            "changes_requested": None,
            "dismissed": None,
            "complete": False,
            "reviewer_independence": "unverified",
            "native_review_decision": native,
            "error": error.to_dict(),
        }
    if reviews is None or not reviews.complete or reviews.truncated:
        return {
            "state": "unknown",
            "approved": None,
            "changes_requested": None,
            "dismissed": None,
            "complete": False,
            "reviewer_independence": "unverified",
            "native_review_decision": native,
            "evidence": "review collection incomplete",
        }
    if not head_sha:
        return {
            "state": "unknown",
            "approved": None,
            "changes_requested": None,
            "dismissed": None,
            "complete": False,
            "reviewer_independence": "unverified",
            "native_review_decision": native,
            "evidence": "current head SHA unknown",
        }

    decisive = {"APPROVED", "CHANGES_REQUESTED", "DISMISSED"}
    non_decisive = {"COMMENTED", "PENDING"}
    latest_decisive: dict[str, dict[str, Any]] = {}
    non_decisive_reviewers: set[str] = set()
    unknown_reviewers: set[str] = set()
    for review in reviews.items:
        if not isinstance(review, dict):
            continue
        user = review.get("user") if isinstance(review.get("user"), dict) else {}
        login = user.get("login")
        if not isinstance(login, str):
            continue
        state = review.get("state")
        if state in non_decisive:
            non_decisive_reviewers.add(login)
            continue
        if state not in decisive:
            unknown_reviewers.add(login)
            continue
        key = (str(review.get("submitted_at") or ""), review.get("id") or 0)
        previous = latest_decisive.get(login)
        if previous is None or key > previous["_key"]:
            latest_decisive[login] = {"_key": key, "review": review}

    exact_head_approvals: list[str] = []
    historical_approvals: list[str] = []
    unresolved_changes: list[str] = []
    dismissed: list[str] = []
    for login, entry in latest_decisive.items():
        review = entry["review"]
        state = review.get("state")
        commit_id = review.get("commit_id")
        if state == "APPROVED" and commit_id == head_sha:
            exact_head_approvals.append(login)
        elif state == "APPROVED":
            historical_approvals.append(login)
        elif state == "CHANGES_REQUESTED":
            unresolved_changes.append(login)
        elif state == "DISMISSED":
            dismissed.append(login)

    approved = bool(exact_head_approvals) and not unresolved_changes
    review_state = "unknown" if unknown_reviewers else "known"
    if unknown_reviewers:
        approved = None
    if native_decision == "CHANGES_REQUESTED":
        approved = False
    if native_decision == "APPROVED" and not exact_head_approvals:
        approved = False

    return {
        "state": review_state,
        "approved": approved,
        "approved_by": sorted(exact_head_approvals),
        "exact_head_approvals_by": sorted(exact_head_approvals),
        "historical_approvals": len(historical_approvals),
        "historical_approvals_by": sorted(historical_approvals),
        "changes_requested": bool(unresolved_changes),
        "changes_requested_by": sorted(unresolved_changes),
        "unresolved_changes_requested_by": sorted(unresolved_changes),
        "dismissed": bool(dismissed),
        "dismissed_by": sorted(dismissed),
        "non_decisive_reviews_by": sorted(non_decisive_reviewers),
        "unknown_review_states_by": sorted(unknown_reviewers),
        "current_head": head_sha,
        "complete": True,
        "reviewer_independence": "unverified",
        "native_review_decision": native,
        "review_count": len(reviews.items),
        "pages": reviews.pages,
    }

def _aggregate_ci(prs: list[dict[str, Any]]) -> dict[str, Any]:
    if not prs:
        return {"state": "none", "value": None, "evidence": "no confirmed delivery pull request"}
    checks = [pr.get("checks", {}) for pr in prs]
    statuses = [pr.get("commit_status", {}) for pr in prs]
    if any(check.get("state") == "unknown" or status.get("state") == "unknown" for check, status in zip(checks, statuses)):
        return {"state": "unknown", "value": None, "evidence": "a check-run or commit-status collection is incomplete"}
    if any(status.get("state") == "pending" for status in statuses) or any(check.get("state") == "pending" for check in checks):
        return {"state": "pending", "value": None, "evidence": "checks are still running"}
    if any(check.get("value") is False for check in checks if check.get("state") == "known") or any(status.get("value") is False for status in statuses if status.get("state") == "known"):
        return {"state": "known", "value": False, "evidence": "a linked pull request has failing checks or commit statuses"}
    if all(check.get("state") in {"none", "known"} and check.get("value") in {None, True} for check in checks) and all(
        status.get("state") in {"none", "known"} and status.get("value") in {None, True} for status in statuses
    ):
        observed = any(check.get("value") is True for check in checks) or any(status.get("value") is True for status in statuses)
        if observed:
            return {"state": "known", "value": True, "evidence": "observed check runs and commit statuses succeeded"}
        return {"state": "none", "value": None, "evidence": "no check runs or commit statuses"}
    return {"state": "unknown", "value": None, "evidence": "no conclusive check state"}


def _pr_facts(
    transport: Transport,
    full_name: str,
    timeline: Paginated | None,
    timeline_error: DevflowError | None,
    closing_result: dict[str, Any] | None,
    closing_error: DevflowError | None,
) -> dict[str, Any]:
    timeline_complete = bool(timeline and timeline.complete and not timeline.truncated and timeline_error is None)
    closing_complete = bool(
        closing_error is None
        and isinstance(closing_result, dict)
        and closing_result.get("complete")
        and not closing_result.get("truncated")
    )
    timeline_prs = _timeline_prs(timeline, timeline_error, full_name)
    confirmed = _closing_prs(closing_result, closing_error, full_name)
    associations = _merge_pr_associations(timeline_prs, confirmed)
    same_repo = [pr for pr in associations if pr.get("same_repository")]
    cross_repo = [pr for pr in associations if not pr.get("same_repository")]
    truncated = len(associations) > 10
    prs: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    for pr in cross_repo:
        prs.append({**pr, "state": "unsupported", "supported": False, "checks": {"state": "unknown", "value": None}, "commit_status": {"state": "unknown", "value": None}, "reviews": {"state": "unknown"}})
    for assoc in same_repo[:10]:
        number = assoc["number"]
        pull, pull_error = _fetch(transport, "/repos/%s/pulls/%d" % (full_name, number))
        if pull_error is not None or not isinstance(pull, dict):
            errors.append({"number": number, "error": (pull_error.to_dict() if pull_error else {"code": "PARSE_ERROR", "message": "pull response invalid"})})
            prs.append({**assoc, "state": "unknown", "supported": True, "checks": {"state": "unknown", "value": None}, "commit_status": {"state": "unknown", "value": None}, "reviews": {"state": "unknown"}})
            continue
        head = pull.get("head") if isinstance(pull.get("head"), dict) else {}
        sha = head.get("sha")
        checks_collection = _fetch_object_pages(
            transport,
            "/repos/%s/commits/%s/check-runs" % (full_name, sha),
            "check_runs",
            max_pages=5,
        ) if sha else {"items": [], "pages": 0, "total_count": None, "observed": 0, "complete": False, "truncated": False, "error": {"code": "PARSE_ERROR", "message": "head SHA missing"}}
        checks = _checks_state(checks_collection, sha)
        commit_status = _commit_status_state(_fetch_commit_status(transport, full_name, sha)) if sha else {"state": "unknown", "value": None, "contexts": [], "complete": False}
        reviews_page, reviews_error = _fetch_list(
            transport,
            "/repos/%s/pulls/%d/reviews" % (full_name, number),
            max_pages=5,
        )
        owner, repo_name = full_name.split("/", 1)
        try:
            native_decision = transport.pull_request_review_decision(owner, repo_name, number)
            native_error = None
        except DevflowError as exc:
            native_decision = None
            native_error = exc
        reviews = _reviews_state(reviews_page, reviews_error, sha, native_decision, native_error)
        if reviews_error is not None:
            errors.append({"number": number, "error": reviews_error.to_dict()})
        prs.append(
            {
                **assoc,
                "state": pull.get("state"),
                "supported": True,
                "title": pull.get("title"),
                "draft": pull.get("draft"),
                "merged_at": pull.get("merged_at"),
                "head_sha": sha,
                "checks": checks,
                "commit_status": commit_status,
                "reviews": reviews,
            }
        )

    delivery = [pr for pr in prs if pr.get("association") == "confirmed_delivery" and pr.get("supported") and pr.get("same_repository")]
    association_state = "known" if timeline_complete and closing_complete and not truncated else "partial" if (timeline_complete or closing_complete) else "unknown"
    if not timeline_complete or not closing_complete or truncated:
        pr_ready = {"state": "unknown", "value": None, "evidence": "PR association collection incomplete"}
        pr_merged = {"state": "unknown", "value": None, "evidence": "PR association collection incomplete"}
        review_approval = {"state": "unknown", "value": None, "evidence": "PR association collection incomplete"}
    elif not delivery:
        pr_ready = {"state": "none", "value": None, "evidence": "no confirmed delivery pull request"}
        pr_merged = {"state": "none", "value": None, "evidence": "no confirmed delivery pull request"}
        review_approval = {"state": "none", "value": None, "evidence": "no confirmed delivery pull request"}
    else:
        if any(pr.get("state") == "unknown" for pr in delivery):
            pr_ready = {"state": "unknown", "value": None, "evidence": "some pull request details are unavailable"}
        else:
            pr_ready = {"state": "known", "value": any(pr.get("state") == "open" and pr.get("draft") is False for pr in delivery), "evidence": "confirmed delivery pull requests"}
        pr_merged = {"state": "known", "value": any(bool(pr.get("merged_at")) for pr in delivery), "evidence": "confirmed delivery pull requests"}
        review_states = [pr.get("reviews", {}).get("state") for pr in delivery]
        if any(state == "unknown" for state in review_states):
            review_approval = {"state": "unknown", "value": None, "evidence": "some reviews are unavailable or incomplete"}
        else:
            approved = any(pr.get("reviews", {}).get("approved") is True for pr in delivery)
            review_approval = {"state": "known", "value": approved, "evidence": "current-head reviews on confirmed delivery pull requests"}

    return {
        "state": "known" if timeline_complete and closing_complete and not truncated else "partial",
        "timeline_pages": timeline.pages if timeline else 0,
        "timeline_complete": timeline_complete,
        "closing_refs_complete": closing_complete,
        "association_state": association_state,
        "prs_truncated": truncated,
        "prs": prs,
        "confirmed_delivery_prs": delivery,
        "cross_referenced_prs": [pr for pr in prs if pr.get("association") == "cross_reference"],
        "pr_ready": pr_ready,
        "ci_green": _aggregate_ci(delivery),
        "required_checks": {"state": "unknown", "value": None, "evidence": "required-check configuration is not queried"},
        "pr_merged": pr_merged,
        "review_approval": review_approval,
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
    owner, name = full_name.split("/", 1)
    issue, issue_error = _fetch(transport, "/repos/%s/issues/%d" % (full_name, issue_number))
    if issue_error is not None or not isinstance(issue, dict):
        if issue_error is not None:
            raise issue_error
        raise DevflowError(PARSE_ERROR, "issue response invalid", {"issue": issue_number})

    field_page, field_error = _fetch_list(
        transport,
        "/repos/%s/issues/%d/issue-field-values" % (full_name, issue_number),
        max_pages=2,
    )
    if field_page is not None and (not field_page.complete or field_page.truncated):
        field_error = DevflowError("INCOMPLETE", "issue field value collection incomplete", {})
    field_values = field_page.items if field_page else None
    blocked_page, blocked_error = _fetch_list(transport, "/repos/%s/issues/%d/dependencies/blocked_by" % (full_name, issue_number))
    blocking_page, blocking_error = _fetch_list(transport, "/repos/%s/issues/%d/dependencies/blocking" % (full_name, issue_number))
    sub_page, sub_error = _fetch_list(transport, "/repos/%s/issues/%d/sub_issues" % (full_name, issue_number))
    timeline, timeline_error = _fetch_list(transport, "/repos/%s/issues/%d/timeline" % (full_name, issue_number), max_pages=5)
    try:
        closing_result = transport.issue_closing_prs(owner, name, issue_number)
        closing_error = None
    except DevflowError as exc:
        closing_result = None
        closing_error = exc

    dependencies_error = blocked_error or blocking_error
    dependencies_complete = bool(
        blocked_page and blocking_page and blocked_page.complete and blocking_page.complete
        and not blocked_page.truncated and not blocking_page.truncated
    )
    sub_complete = bool(sub_page and sub_page.complete and not sub_page.truncated)
    normalized = normalize_issue(
        issue,
        config,
        field_values=field_values,
        field_error=field_error,
        blocked_by=blocked_page.items if blocked_page else None,
        blocking=blocking_page.items if blocking_page else None,
        dependencies_error=dependencies_error,
        dependencies_complete=dependencies_complete,
        sub_issues=sub_page.items if sub_page else None,
        sub_issues_error=sub_error,
        sub_issues_complete=sub_complete,
    )
    normalized["body_sha256"] = body_sha256(str(issue.get("body") or ""))
    normalized["node_id"] = issue.get("node_id")
    normalized["assignees"] = [
        entry["login"] for entry in issue.get("assignees", [])
        if isinstance(entry, dict) and isinstance(entry.get("login"), str)
    ]
    normalized["snapshot"] = parse_snapshot_section(str(issue.get("body") or ""))
    if include_body:
        normalized["body"] = issue.get("body") or ""

    facts = _pr_facts(transport, full_name, timeline, timeline_error, closing_result, closing_error)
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
    if field_error is not None:
        warnings.append("issue field values unavailable: %s" % field_error.code)
    if sub_error is not None or not sub_complete:
        warnings.append("sub-issues unavailable or incomplete")
    if dependencies_error is not None or not dependencies_complete:
        warnings.append("dependencies unavailable or incomplete")
    if timeline_error is not None or not (timeline and timeline.complete and not timeline.truncated):
        warnings.append("timeline unavailable or incomplete; PR facts may be partial")
    if closing_error is not None:
        warnings.append("confirmed delivery association unavailable: %s" % closing_error.code)
    elif isinstance(closing_result, dict) and (not closing_result.get("complete") or closing_result.get("truncated")):
        warnings.append("confirmed delivery association collection is incomplete or truncated")
    for error in facts.get("errors", []):
        warnings.append("pull request %s: %s" % (error.get("number"), (error.get("error") or {}).get("code", "unknown")))

    unknown_facts = list(normalized["unknown_facts"])
    if facts.get("association_state") != "known":
        unknown_facts.append("pr_association")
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
        "has_confirmed_delivery_pr": bool(facts.get("confirmed_delivery_prs")),
        "has_cross_referenced_pr": bool(facts.get("cross_referenced_prs")),
        "pr_association_state": facts.get("association_state"),
        "prs_truncated": facts.get("prs_truncated"),
        "pr_ready": facts.get("pr_ready", {}).get("value"),
        "pr_ready_state": facts.get("pr_ready", {}).get("state"),
        "ci_green": facts.get("ci_green", {}).get("value"),
        "ci_green_state": facts.get("ci_green", {}).get("state"),
        "required_checks_state": facts.get("required_checks", {}).get("state"),
        "pr_merged": facts.get("pr_merged", {}).get("value"),
        "pr_merged_state": facts.get("pr_merged", {}).get("state"),
        "review_approval": facts.get("review_approval", {}).get("value"),
        "review_approval_state": facts.get("review_approval", {}).get("state"),
        "reviewer_independence": "unverified",
    }

    return {
        "ok": True,
        "command": "status",
        "policy_mode": config.policy_mode,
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


def _overview_issue(issue: dict[str, Any], config: ConfigResult) -> dict[str, Any]:
    status = issue.get("status") if isinstance(issue.get("status"), dict) else {}
    issue_type = issue.get("issue_type") if isinstance(issue.get("issue_type"), dict) else {}
    labels = label_names(issue.get("labels"))
    classification = (config.effective or {}).get("classification") or {} if config.valid else {}
    if classification.get("mode") == "labels":
        matched = sorted(label for label in labels if label in RISK_LABELS)
        risk = {"state": "known", "value": RISK_LABELS[matched[0]]} if len(matched) == 1 else (
            {"state": "conflict", "value": None} if len(matched) > 1 else {"state": "unknown", "value": None}
        )
    else:
        risk = {"state": "not_collected", "value": None}
    assignees = [entry.get("login") for entry in issue.get("assignees", []) if isinstance(entry, dict) and entry.get("login")]
    return {
        "number": issue.get("number"),
        "title": issue.get("title"),
        "url": issue.get("html_url"),
        "updated_at": issue.get("updated_at"),
        "status": {"name": status.get("name"), "category": status.get("category")} if status else {"name": None, "category": None},
        "type": {"state": "known", "value": issue_type.get("name")} if issue_type.get("name") else {"state": "unknown", "value": None},
        "risk": risk,
        "labels": labels,
        "assignees": assignees,
    }


def build_project_status(
    transport: Transport,
    identity: IdentityResult,
    config: ConfigResult,
    max_pages: int = 5,
    blocker_sample: int = 10,
) -> dict[str, Any]:
    full_name = identity.repository["full_name"]
    issues_page, issues_error = _fetch_list(
        transport,
        "/repos/%s/issues" % full_name,
        {"state": "open"},
        max_pages=max_pages,
    )
    open_issues = [
        issue for issue in (issues_page.items if issues_page else [])
        if isinstance(issue, dict) and issue.get("pull_request") is None
    ]
    overview = [_overview_issue(issue, config) for issue in open_issues]

    lifecycle_groups: dict[str, int] = {}
    type_known = type_unknown = risk_known = risk_unknown = risk_conflict = risk_not_collected = 0
    assignee_counts: dict[str, int] = {}
    unassigned: list[int] = []
    for issue in overview:
        status_name = (issue.get("status") or {}).get("name") or "unknown"
        lifecycle_groups[status_name] = lifecycle_groups.get(status_name, 0) + 1
        if issue["type"]["state"] == "known":
            type_known += 1
        else:
            type_unknown += 1
        risk_state = issue["risk"]["state"]
        if risk_state == "known":
            risk_known += 1
        elif risk_state == "conflict":
            risk_conflict += 1
        elif risk_state == "not_collected":
            risk_not_collected += 1
        else:
            risk_unknown += 1
        if issue["assignees"]:
            for login in issue["assignees"]:
                assignee_counts[login] = assignee_counts.get(login, 0) + 1
        else:
            unassigned.append(issue["number"])

    sample = overview[:blocker_sample]
    blocked_issues: list[dict[str, Any]] = []
    blocker_errors: list[dict[str, Any]] = []
    blocker_complete = len(overview) <= blocker_sample
    for issue in sample:
        page, error = _fetch_list(
            transport,
            "/repos/%s/issues/%d/dependencies/blocked_by" % (full_name, issue["number"]),
            max_pages=1,
        )
        if error is not None or page is None or not page.complete or page.truncated:
            blocker_complete = False
            blocker_errors.append({"number": issue["number"], "error": error.to_dict() if error else {"code": "PARSE_ERROR", "message": "incomplete dependency page"}})
            continue
        open_blockers = [
            {"number": blocker.get("number"), "title": blocker.get("title"), "state": blocker.get("state"), "url": blocker.get("html_url")}
            for blocker in page.items
            if isinstance(blocker, dict) and blocker.get("state") == "open"
        ]
        if open_blockers:
            blocked_issues.append({"number": issue["number"], "title": issue["title"], "blockers": open_blockers})
    blockers_state = "complete" if blocker_complete and not blocker_errors else "partial" if sample else "unknown"

    pulls_page, pulls_error = _fetch_list(
        transport,
        "/repos/%s/pulls" % full_name,
        {"state": "open"},
        max_pages=max_pages,
    )
    open_prs = [
        {
            "number": pull.get("number"),
            "title": pull.get("title"),
            "url": pull.get("html_url"),
            "draft": pull.get("draft"),
            "author": (pull.get("user") or {}).get("login") if isinstance(pull.get("user"), dict) else None,
            "head_sha": (pull.get("head") or {}).get("sha") if isinstance(pull.get("head"), dict) else None,
            "updated_at": pull.get("updated_at"),
        }
        for pull in (pulls_page.items if pulls_page else [])
        if isinstance(pull, dict)
    ]

    capabilities = discover_capabilities(transport, identity, config, sample_issue=overview[0]["number"] if overview else None)
    warnings = list(identity.warnings) + list(capabilities.get("warnings", []))
    if issues_error is not None or issues_page is None or not issues_page.complete or issues_page.truncated:
        warnings.append("open issue list unavailable or incomplete")
    if pulls_error is not None or pulls_page is None or not pulls_page.complete or pulls_page.truncated:
        warnings.append("open PR list unavailable or incomplete")
    if blockers_state != "complete":
        warnings.append("blocker information is partial or unavailable")

    unknowns: list[str] = []
    if issues_error is not None or issues_page is None or not issues_page.complete or issues_page.truncated:
        unknowns.append("open_issues")
    if pulls_error is not None or pulls_page is None or not pulls_page.complete or pulls_page.truncated:
        unknowns.append("open_prs")
    if blockers_state != "complete":
        unknowns.append("blockers")
    if risk_not_collected:
        unknowns.append("risk_native_fields_not_collected")

    signals = {
        "open_issue_numbers": [issue["number"] for issue in overview],
        "open_pr_numbers": [pull["number"] for pull in open_prs],
        "unassigned_issue_numbers": unassigned,
        "unknown_type_issue_numbers": [issue["number"] for issue in overview if issue["type"]["state"] != "known"],
        "unknown_risk_issue_numbers": [issue["number"] for issue in overview if issue["risk"]["state"] != "known"],
        "blocked_issue_numbers": [issue["number"] for issue in blocked_issues],
        "draft_pr_numbers": [pull["number"] for pull in open_prs if pull.get("draft")],
        "unknowns": sorted(set(unknowns)),
        "authority_mismatch": capabilities.get("authority_mismatch", False),
    }

    return {
        "ok": True,
        "command": "status",
        "scope": "project",
        "policy_mode": config.policy_mode,
        "repository": identity.repository,
        "authority": {
            "lifecycle": config.effective["lifecycle_authority"] if config.valid and config.effective else None,
            "classification": config.effective["classification"]["mode"] if config.valid and config.effective else None,
            "board_tier": config.effective["board"]["tier"] if config.valid and config.effective else None,
        },
        "open_issues": overview,
        "lifecycle_groups": lifecycle_groups,
        "classification_counts": {
            "type_known": type_known,
            "type_unknown": type_unknown,
            "risk_known": risk_known,
            "risk_unknown": risk_unknown,
            "risk_conflict": risk_conflict,
            "risk_not_collected": risk_not_collected,
        },
        "assignees": [{"login": login, "count": count} for login, count in sorted(assignee_counts.items())],
        "unassigned_issue_numbers": unassigned,
        "blockers": {
            "state": blockers_state,
            "sampled_issues": len(sample),
            "blocked_issues": blocked_issues,
            "errors": blocker_errors,
        },
        "open_prs": open_prs,
        "pagination": {
            "open_issues": issues_page.to_dict() if issues_page else {"items": [], "pages": 0, "complete": False, "truncated": False},
            "open_prs": pulls_page.to_dict() if pulls_page else {"items": [], "pages": 0, "complete": False, "truncated": False},
            "blockers": {"state": blockers_state, "sampled_issues": len(sample)},
        },
        "capabilities": capabilities,
        "signals": signals,
        "warnings": warnings,
    }
