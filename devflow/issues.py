"""Authorized issue create/update with pre-read, post-read, and reconciliation.

The executor is deliberately narrow: explicit operations, validated payloads,
a pre-write read, a post-write read, and a durable-boundary report. GitHub
issue metadata has no compare-and-swap, so this module never claims atomic
prevention of concurrent writes.
"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from .audit import duplicate_candidates
from .config import ConfigResult
from .errors import (
    AUTHORITY_UNAVAILABLE,
    CAPABILITY_MISSING,
    CONFLICT,
    IDENTITY_MISMATCH,
    NOT_FOUND,
    POLICY_REFUSED,
    RESULT_UNKNOWN,
    STALE_SNAPSHOT,
    UNSUPPORTED,
    DevflowError,
)
from .identity import IdentityResult
from .lifecycle import (
    OPEN_STATUSES,
    RISK_TO_LABEL,
    STATUS_TO_LABEL,
    body_sha256,
    lifecycle_label_transition,
    replace_snapshot,
    risk_label_transition,
    status_state,
    validate_risk,
    validate_status,
)
from .normalize import RISK_LABELS
from .outcomes import WriteReport
from .transport import Transport
from .write_safety import (
    issue_types,
    labels_by_name,
    planning_statuses,
    preflight_write,
    require_labels_exist,
    risk_field_definition,
)


@dataclass
class CreateRequest:
    title: str
    body: str | None = None
    issue_type: str | None = None
    status: str | None = None
    risk: str | None = None
    labels: list[str] = field(default_factory=list)
    owner: str | None = None
    parent: int | None = None
    search_terms: list[str] = field(default_factory=list)
    allow_duplicate_candidates: bool = False
    authorized: bool = False


@dataclass
class UpdateRequest:
    issue_number: int
    title: str | None = None
    body: str | None = None
    snapshot: str | None = None
    issue_type: str | None = None
    status: str | None = None
    risk: str | None = None
    add_labels: list[str] = field(default_factory=list)
    remove_labels: list[str] = field(default_factory=list)
    owner: str | None = None
    take_ownership: bool = False
    duplicate_of: int | None = None
    add_blocked_by: list[int] = field(default_factory=list)
    remove_blocked_by: list[int] = field(default_factory=list)
    add_sub_issues: list[int] = field(default_factory=list)
    remove_sub_issues: list[int] = field(default_factory=list)
    expect_updated_at: str | None = None
    expect_body_sha256: str | None = None
    authorized: bool = False


def _split(full_name: str) -> tuple[str, str]:
    parts = full_name.split("/", 1)
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise DevflowError(IDENTITY_MISMATCH, "target repository is not owner/name", {"full_name": full_name})
    return parts[0], parts[1]


def _issue_path(full_name: str, number: int) -> str:
    return "/repos/%s/issues/%d" % (full_name, number)


def read_issue(transport: Transport, full_name: str, number: int) -> dict[str, Any]:
    data = transport.rest_get(_issue_path(full_name, number))
    if not isinstance(data, dict):
        raise DevflowError(NOT_FOUND, "issue response is not an object", {"issue": number})
    if data.get("number") != number:
        raise DevflowError(
            IDENTITY_MISMATCH,
            "issue response number does not match the requested issue",
            {"requested": number, "actual": data.get("number")},
        )
    repository_url = data.get("repository_url")
    html_url = str(data.get("html_url") or "")
    expected_repo_path = "/repos/%s" % full_name
    if isinstance(repository_url, str) and not repository_url.rstrip("/").casefold().endswith(
        expected_repo_path.casefold()
    ):
        raise DevflowError(
            IDENTITY_MISMATCH,
            "issue belongs to a different repository",
            {"expected": expected_repo_path, "actual": repository_url},
        )
    if not isinstance(repository_url, str) and html_url:
        expected_prefix = "https://github.com/%s/issues/%d" % (full_name, number)
        if not html_url.casefold().startswith(expected_prefix.casefold()):
            raise DevflowError(
                IDENTITY_MISMATCH,
                "issue URL does not match the target repository",
                {"expected": expected_prefix, "actual": html_url},
            )
    return data


def _read_labels(transport: Transport, full_name: str, number: int) -> tuple[list[str], bool]:
    paginated = transport.rest_list("%s/labels" % _issue_path(full_name, number))
    names = []
    for item in paginated.items:
        if isinstance(item, dict) and isinstance(item.get("name"), str):
            names.append(item["name"])
    return names, paginated.complete


def _read_field_values(transport: Transport, full_name: str, number: int) -> tuple[list[dict[str, Any]], bool]:
    paginated = transport.rest_list(
        "%s/issue-field-values" % _issue_path(full_name, number),
        max_pages=10,
    )
    if not paginated.complete:
        raise DevflowError(
            CAPABILITY_MISSING,
            "issue field value list is incomplete; refusing to modify fields",
            {"pages": paginated.pages, "truncated": paginated.truncated},
        )
    values: list[dict[str, Any]] = []
    seen_ids: set[int] = set()
    for item in paginated.items:
        if not isinstance(item, dict):
            raise DevflowError(CAPABILITY_MISSING, "issue field value is not an object", {})
        field_id = item.get("issue_field_id")
        if not isinstance(field_id, int) or isinstance(field_id, bool) or field_id < 1:
            raise DevflowError(CAPABILITY_MISSING, "issue field value has no numeric field id", {})
        if field_id in seen_ids:
            raise DevflowError(CAPABILITY_MISSING, "duplicate issue field value id", {"field_id": field_id})
        seen_ids.add(field_id)
        data_type = item.get("data_type")
        if data_type not in {"text", "single_select", "multi_select", "number", "date"}:
            raise DevflowError(
                CAPABILITY_MISSING,
                "existing issue field type cannot be preserved safely",
                {"field_id": field_id, "data_type": data_type},
            )
        value = _field_value(item)
        if value is None:
            raise DevflowError(
                CAPABILITY_MISSING,
                "existing issue field value cannot be read safely",
                {"field_id": field_id},
            )
        if isinstance(value, dict):
            raise DevflowError(
                CAPABILITY_MISSING,
                "existing issue field value has an unsupported shape",
                {"field_id": field_id},
            )
        if isinstance(value, list) and (
            not value or any(isinstance(entry, (dict, list)) or entry is None for entry in value)
        ):
            raise DevflowError(
                CAPABILITY_MISSING,
                "existing issue field list value has an unsupported shape",
                {"field_id": field_id},
            )
        values.append(copy.deepcopy(item))
    return values, True


def _repository_from_relationship(item: dict[str, Any]) -> str | None:
    repository = item.get("repository")
    if isinstance(repository, dict) and isinstance(repository.get("full_name"), str):
        return repository["full_name"]
    for key in ("repository_url", "html_url"):
        value = item.get(key)
        if not isinstance(value, str):
            continue
        match = re.search(r"/repos/([^/]+)/([^/]+)$", value.rstrip("/"))
        if match:
            return "%s/%s" % (match.group(1), match.group(2))
        match = re.search(r"github\.com/([^/]+)/([^/]+)/issues/\d+$", value.rstrip("/"))
        if match:
            return "%s/%s" % (match.group(1), match.group(2))
    return None


def _relationship_entries(
    transport: Transport, full_name: str, number: int, relation: str
) -> tuple[list[dict[str, Any]], bool]:
    paginated = transport.rest_list("%s/%s" % (_issue_path(full_name, number), relation))
    entries: list[dict[str, Any]] = []
    for item in paginated.items:
        if not isinstance(item, dict):
            continue
        issue_number = item.get("number")
        issue_id = item.get("id")
        entries.append(
            {
                "number": issue_number if isinstance(issue_number, int) else None,
                "id": issue_id if isinstance(issue_id, int) and not isinstance(issue_id, bool) else None,
                "repository": _repository_from_relationship(item),
            }
        )
    return entries, paginated.complete


def _relationship_match(
    entry: dict[str, Any],
    target_full_name: str,
    target_number: int,
    target_id: int,
) -> str:
    """Classify one relationship entry: match/foreign/unknown/other."""
    identical_number = entry.get("number") == target_number
    same_repository = (
        isinstance(entry.get("repository"), str)
        and entry["repository"].casefold() == target_full_name.casefold()
    )
    if isinstance(entry.get("id"), int) and entry["id"] == target_id:
        return "match"
    if identical_number and same_repository:
        if isinstance(entry.get("id"), int):
            return "conflict"
        return "match"
    if identical_number:
        if isinstance(entry.get("repository"), str):
            return "foreign"
        return "unknown"
    return "other"


def _relationship_state(
    entries: list[dict[str, Any]],
    target_full_name: str,
    target_number: int,
    target_id: int,
) -> str:
    states = [_relationship_match(entry, target_full_name, target_number, target_id) for entry in entries]
    if "match" in states:
        return "match"
    if "conflict" in states or "unknown" in states:
        return "unknown"
    if "foreign" in states:
        return "foreign"
    return "absent"


def _foreign_relationships(
    entries: list[dict[str, Any]],
    target_full_name: str,
    target_number: int,
    target_id: int,
) -> list[dict[str, Any]]:
    return [
        entry
        for entry in entries
        if _relationship_match(entry, target_full_name, target_number, target_id) == "foreign"
    ]


def _resolve_issue_id(transport: Transport, full_name: str, number: int) -> int:
    data = read_issue(transport, full_name, number)
    identifier = data.get("id")
    if not isinstance(identifier, int) or isinstance(identifier, bool) or identifier < 1:
        raise DevflowError(
            CAPABILITY_MISSING,
            "issue response has no numeric database id",
            {"issue": number},
        )
    return identifier


def _status_name(issue: dict[str, Any]) -> str | None:
    status = issue.get("status")
    if isinstance(status, dict) and isinstance(status.get("name"), str):
        return status["name"]
    return None


def _type_name(issue: dict[str, Any]) -> str | None:
    for key in ("issue_type", "type"):
        issue_type = issue.get(key)
        if isinstance(issue_type, dict) and isinstance(issue_type.get("name"), str):
            return issue_type["name"]
    return None


def _assignees(issue: dict[str, Any]) -> list[str]:
    values = issue.get("assignees")
    if not isinstance(values, list):
        return []
    result = []
    for item in values:
        if isinstance(item, dict) and isinstance(item.get("login"), str):
            result.append(item["login"])
        elif isinstance(item, str):
            result.append(item)
    return result


def _casefold_set(values: list[str]) -> set[str]:
    return {value.casefold() for value in values}


def _has_label(labels: list[str], name: str) -> bool:
    return name.casefold() in _casefold_set(labels)


def _field_value(raw: dict[str, Any]) -> Any:
    value = raw.get("value")
    if value is None and isinstance(raw.get("single_select_option"), dict):
        value = raw["single_select_option"].get("name")
    return value


def _field_values_by_id(values: list[dict[str, Any]]) -> dict[int, Any]:
    result: dict[int, Any] = {}
    for item in values:
        field_id = item.get("issue_field_id", item.get("field_id"))
        if isinstance(field_id, int) and not isinstance(field_id, bool):
            result[field_id] = _field_value(item)
    return result


def _safe_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Avoid echoing full issue bodies in machine-readable reports."""
    result = dict(payload)
    if isinstance(result.get("body"), str):
        body = result["body"]
        result["body"] = {"sha256": body_sha256(body), "length": len(body)}
    return result


def _requested_status(config: ConfigResult, value: str | None) -> str | None:
    if value is not None:
        return validate_status(value)
    if config.effective and config.effective["lifecycle_authority"] == "labels":
        return "Backlog"
    return None


def _require_status_supported(
    transport: Transport, full_name: str, config: ConfigResult, status: str
) -> None:
    authority = (config.effective or {}).get("lifecycle_authority")
    if authority == "native_status":
        available = planning_statuses(transport, full_name)
        if status not in available:
            raise DevflowError(
                UNSUPPORTED,
                "native status is not available in this repository",
                {"status": status, "available": available},
            )
    elif authority == "labels":
        target = STATUS_TO_LABEL[status]
        existing = labels_by_name(transport, full_name)
        if target.casefold() not in existing:
            raise DevflowError(
                AUTHORITY_UNAVAILABLE,
                "configured lifecycle label is missing; run label preview and explicit setup",
                {"missing": [target]},
            )
    else:
        raise DevflowError(AUTHORITY_UNAVAILABLE, "no lifecycle authority is configured", {})


def _require_type_supported(transport: Transport, full_name: str, issue_type: str) -> None:
    available = issue_types(transport, full_name)
    if issue_type not in available:
        raise DevflowError(
            UNSUPPORTED,
            "requested issue type is not available",
            {"type": issue_type, "available": available},
        )


def _require_risk_supported(
    transport: Transport,
    full_name: str,
    config: ConfigResult,
    risk: str,
) -> dict[str, Any] | None:
    validate_risk(risk)
    classification = (config.effective or {}).get("classification") or {}
    mode = classification.get("mode")
    if mode == "native_fields":
        owner, name = _split(full_name)
        return risk_field_definition(
            transport,
            owner,
            name,
            classification.get("risk_field") or "Risk",
            classification.get("risk_options") or {},
        )
    if mode == "labels":
        target = RISK_TO_LABEL[risk]
        require_labels_exist(transport, full_name, [target])
        return None
    raise DevflowError(
        CAPABILITY_MISSING,
        "no classification authority is configured",
        {"mode": mode},
    )


def _field_write_plan(
    current: list[dict[str, Any]], field_id: int, value: str
) -> tuple[list[dict[str, Any]], list[int]]:
    """Plan a non-destructive field update and list untouched field ids."""
    preserved: list[int] = []
    for item in current:
        current_id = item.get("issue_field_id")
        if not isinstance(current_id, int) or isinstance(current_id, bool):
            raise DevflowError(
                CAPABILITY_MISSING,
                "existing issue field value cannot be preserved safely",
                {"field": item.get("issue_field_name")},
            )
        if current_id != field_id:
            preserved.append(current_id)
    return [{"field_id": field_id, "value": value}], preserved


def _duplicate_check(
    transport: Transport,
    full_name: str,
    title: str,
    search_terms: list[str],
    allow_candidates: bool,
) -> dict[str, Any]:
    if not [term for term in search_terms if term.strip()]:
        raise DevflowError(
            POLICY_REFUSED,
            "create requires at least one duplicate search term supplied by the Skill",
            {"reason": "duplicate_check_not_run"},
        )
    result = duplicate_candidates(
        transport,
        full_name,
        {"title": title},
        search_terms=search_terms,
    )
    if result.get("state") == "known" and not allow_candidates:
        raise DevflowError(
            POLICY_REFUSED,
            "duplicate candidates exist; review them and pass explicit acknowledgement to create",
            {"reason": "duplicate_candidates_present", "duplicate_candidates": result},
        )
    return result


def _validate_requested_labels(
    labels: list[str],
    lifecycle_authority: str,
    classification_mode: str,
    planned_status_label: str | None,
    planned_risk_label: str | None,
) -> None:
    """Prevent direct tampering with the selected lifecycle/classification authority."""
    for label in labels:
        if label in STATUS_TO_LABEL.values():
            if lifecycle_authority != "labels":
                raise DevflowError(
                    POLICY_REFUSED,
                    "lifecycle labels are not writable when native status is authoritative",
                    {"label": label, "lifecycle_authority": lifecycle_authority},
                )
            if planned_status_label is None:
                raise DevflowError(
                    POLICY_REFUSED,
                    "a lifecycle label requires an explicit lifecycle status",
                    {"label": label},
                )
            if label.casefold() != planned_status_label.casefold():
                raise DevflowError(
                    POLICY_REFUSED,
                    "requested lifecycle label conflicts with the requested status",
                    {"label": label, "status_label": planned_status_label},
                )
        if label in RISK_LABELS:
            if classification_mode != "labels":
                raise DevflowError(
                    POLICY_REFUSED,
                    "risk labels are not writable when native fields are authoritative",
                    {"label": label, "classification_mode": classification_mode},
                )
            if planned_risk_label is None:
                raise DevflowError(
                    POLICY_REFUSED,
                    "a risk label requires an explicit risk value",
                    {"label": label},
                )
            if label.casefold() != planned_risk_label.casefold():
                raise DevflowError(
                    POLICY_REFUSED,
                    "requested risk label conflicts with the requested risk",
                    {"label": label, "risk_label": planned_risk_label},
                )


def _build_create_payload(
    transport: Transport,
    identity: IdentityResult,
    config: ConfigResult,
    request: CreateRequest,
    status: str | None,
    risk_field: dict[str, Any] | None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    full_name = identity.repository["full_name"]
    payload: dict[str, Any] = {"title": request.title}
    if request.body is not None:
        payload["body"] = request.body
    if request.issue_type:
        _require_type_supported(transport, full_name, request.issue_type)
        payload["type"] = request.issue_type
    if status:
        if status not in OPEN_STATUSES:
            raise DevflowError(
                POLICY_REFUSED,
                "a new issue can start only in an open lifecycle state",
                {"status": status, "allowed": sorted(OPEN_STATUSES)},
            )
        _require_status_supported(transport, full_name, config, status)
        if (config.effective or {}).get("lifecycle_authority") == "native_status":
            payload["status"] = status
    labels = list(request.labels)
    if status and (config.effective or {}).get("lifecycle_authority") == "labels":
        labels.append(STATUS_TO_LABEL[status])
    if request.risk:
        if (config.effective or {}).get("classification", {}).get("mode") == "labels":
            labels.append(RISK_TO_LABEL[request.risk])
        elif risk_field is not None:
            option = config.effective["classification"]["risk_options"][
                {"Lightweight": "lightweight", "Standard": "standard", "High-risk": "high"}[request.risk]
            ]
            payload["issue_field_values"] = [{"field_id": risk_field["id"], "value": option}]
    deduped_labels = sorted({label for label in labels})
    if deduped_labels:
        require_labels_exist(transport, full_name, deduped_labels)
        payload["labels"] = deduped_labels
    if request.owner:
        payload["assignees"] = [request.owner]
    if request.parent is not None:
        parent_id = _resolve_issue_id(transport, full_name, request.parent)
        payload["parent_issue_id"] = parent_id
    return payload, {"labels": deduped_labels, "status": status}


def _parse_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _reconcile_create(
    transport: Transport,
    identity: IdentityResult,
    request: CreateRequest,
    actor: str | None,
    started_at: str,
) -> dict[str, Any]:
    full_name = identity.repository["full_name"]
    safe_title = " ".join(re.findall(r"[A-Za-z0-9_.-]+", request.title))[:200]
    if safe_title:
        query = 'repo:%s is:issue in:title %s created:>=%s' % (
            full_name,
            safe_title,
            started_at,
        )
    else:
        query = "repo:%s is:issue created:>=%s" % (full_name, started_at)
    if actor:
        query += " author:%s" % actor
    try:
        data = transport.rest_get(
            "/search/issues",
            {"q": query, "sort": "created", "order": "desc", "per_page": 30},
        )
    except DevflowError as exc:
        return {"state": "unavailable", "query": query, "error": exc.to_dict()}
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        return {"state": "unavailable", "query": query, "error": {"code": "PARSE_ERROR"}}
    if not actor:
        return {
            "state": "unverified",
            "query": query,
            "reason": "authenticated actor is unavailable",
        }
    incomplete = data.get("incomplete_results")
    if incomplete is True:
        return {
            "state": "incomplete",
            "query": query,
            "reason": "search reported incomplete_results=true",
        }
    total_count = data.get("total_count")
    items = data["items"]
    if not isinstance(total_count, int) or total_count < 0:
        return {
            "state": "unverified",
            "query": query,
            "reason": "search total_count is unavailable",
        }
    if total_count > len(items):
        return {
            "state": "truncated",
            "query": query,
            "total_count": total_count,
            "returned": len(items),
            "reason": "search result set is larger than the bounded page",
        }
    if total_count < len(items):
        return {
            "state": "unverified",
            "query": query,
            "reason": "search total_count is inconsistent with the returned items",
        }
    started = _parse_timestamp(started_at)
    if started is None:
        return {"state": "unverified", "query": query, "reason": "create start time is unreadable"}
    candidates: list[dict[str, Any]] = []
    uncertain: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict) or item.get("title") != request.title:
            continue
        number = item.get("number")
        if not isinstance(number, int):
            uncertain.append({"reason": "candidate number is missing"})
            continue
        candidate_repository = _repository_from_relationship(item)
        if candidate_repository is None:
            uncertain.append({"number": number, "reason": "candidate repository identity is missing"})
            continue
        if candidate_repository.casefold() != full_name.casefold():
            continue
        user = item.get("user")
        login = user.get("login") if isinstance(user, dict) else None
        if not isinstance(login, str):
            uncertain.append({"number": number, "reason": "candidate author is missing"})
            continue
        if login.casefold() != actor.casefold():
            continue
        created = _parse_timestamp(item.get("created_at"))
        if created is None:
            uncertain.append({"number": number, "reason": "candidate creation time is missing"})
            continue
        if created < started:
            continue
        if request.body is not None:
            candidate_body = item.get("body")
            if not isinstance(candidate_body, str):
                uncertain.append({"number": number, "reason": "candidate body is missing"})
                continue
            if candidate_body != request.body:
                continue
        candidates.append(
            {
                "number": number,
                "repository": candidate_repository,
                "author": login,
                "created_at": item.get("created_at"),
            }
        )
    if uncertain:
        return {
            "state": "unverified",
            "query": query,
            "reasons": uncertain,
            "reason": "candidate attribution cannot be confirmed",
        }
    if len(candidates) == 1:
        return {
            "state": "candidate",
            "attribution": "unverified",
            "query": query,
            "issue_number": candidates[0]["number"],
            "candidate": candidates[0],
        }
    if len(candidates) > 1:
        return {
            "state": "ambiguous",
            "query": query,
            "candidates": [item["number"] for item in candidates],
        }
    return {"state": "not_found", "query": query, "total_count": total_count}


def _create_item_names(
    request: CreateRequest, status: str | None, planned: dict[str, Any]
) -> list[str]:
    items = ["title"]
    if request.body is not None:
        items.append("body")
    if status is not None:
        items.append("status")
    if request.issue_type:
        items.append("type")
    if request.risk:
        items.append("risk")
    if request.owner:
        items.append("owner")
    if request.parent is not None:
        items.append("parent")
    items.extend("label:%s" % label for label in planned.get("labels", []))
    return items


def _verify_create(
    transport: Transport,
    identity: IdentityResult,
    config: ConfigResult,
    request: CreateRequest,
    number: int,
    report: WriteReport,
    status: str | None,
    risk_field: dict[str, Any] | None,
    expected_labels: list[str],
) -> None:
    full_name = identity.repository["full_name"]
    try:
        issue = read_issue(transport, full_name, number)
    except DevflowError as exc:
        report.warnings.append("post-write issue read failed: %s" % exc.code)
        for item in _create_item_names(request, status, {"labels": expected_labels}):
            report.mark_unverified(item)
        return
    report.evidence["issue"] = {
        "number": issue.get("number"),
        "state": issue.get("state"),
        "updated_at": issue.get("updated_at"),
        "html_url": issue.get("html_url"),
    }
    if issue.get("title") == request.title:
        report.mark_verified("title")
    else:
        report.mark_failed("title")
    if request.body is not None:
        if issue.get("body") == request.body:
            report.mark_verified("body")
        else:
            report.mark_failed("body")
    authority = (config.effective or {}).get("lifecycle_authority")
    try:
        labels, labels_complete = _read_labels(transport, full_name, number)
    except DevflowError:
        labels, labels_complete = [], False
    if status is not None:
        if authority == "native_status":
            if _status_name(issue) == status:
                report.mark_verified("status")
            else:
                report.mark_failed("status")
        else:
            target = STATUS_TO_LABEL[status]
            lifecycle_labels = [label for label in labels if label in STATUS_TO_LABEL.values()]
            if labels_complete and lifecycle_labels == [target]:
                report.mark_verified("status")
            elif labels_complete:
                report.mark_failed("status")
            else:
                report.mark_unverified("status")
    if request.issue_type:
        if _type_name(issue) == request.issue_type:
            report.mark_verified("type")
        else:
            report.mark_failed("type")
    if request.risk:
        if (config.effective or {})["classification"]["mode"] == "labels":
            target = RISK_TO_LABEL[request.risk]
            risk_labels = [label for label in labels if label in RISK_LABELS]
            if labels_complete and risk_labels == [target]:
                report.mark_verified("risk")
            elif labels_complete:
                report.mark_failed("risk")
            else:
                report.mark_unverified("risk")
        else:
            try:
                values, _ = _read_field_values(transport, full_name, number)
            except DevflowError:
                report.mark_unverified("risk")
            else:
                option = config.effective["classification"]["risk_options"][
                    {"Lightweight": "lightweight", "Standard": "standard", "High-risk": "high"}[request.risk]
                ]
                actual = _field_values_by_id(values).get(risk_field["id"]) if risk_field else None
                if actual == option:
                    report.mark_verified("risk")
                else:
                    report.mark_failed("risk")
    for label in expected_labels:
        if labels_complete and _has_label(labels, label):
            report.mark_verified("label:%s" % label)
        elif labels_complete:
            report.mark_failed("label:%s" % label)
        else:
            report.mark_unverified("label:%s" % label)
    if request.owner:
        if request.owner in _assignees(issue):
            report.mark_verified("owner")
        else:
            report.mark_failed("owner")
    if request.parent is not None:
        try:
            children, complete = _relationship_entries(transport, full_name, request.parent, "sub_issues")
        except DevflowError:
            report.mark_unverified("parent")
        else:
            target_id = issue.get("id") if isinstance(issue.get("id"), int) else -1
            state = _relationship_state(children, full_name, number, target_id)
            if complete and state == "match":
                report.mark_verified("parent")
            elif complete and state in {"absent", "foreign", "conflict"}:
                report.mark_failed("parent")
            else:
                report.mark_unverified("parent")


def create_issue(
    transport: Transport,
    identity: IdentityResult,
    config: ConfigResult,
    request: CreateRequest,
) -> dict[str, Any]:
    authorization = preflight_write(transport, identity, config, request.authorized, "issue_write")
    full_name = identity.repository["full_name"]
    if request.body is None:
        raise DevflowError(
            POLICY_REFUSED,
            "create requires a human-readable issue body",
            {"reason": "body_required"},
        )
    status = _requested_status(config, request.status)
    if request.risk:
        validate_risk(request.risk)
    authority = (config.effective or {}).get("lifecycle_authority")
    classification_mode = (config.effective or {}).get("classification", {}).get("mode")
    status_label = STATUS_TO_LABEL[status] if status and authority == "labels" else None
    risk_label = (
        RISK_TO_LABEL[request.risk]
        if request.risk and classification_mode == "labels"
        else None
    )
    _validate_requested_labels(
        request.labels,
        authority,
        classification_mode,
        status_label,
        risk_label,
    )
    risk_field = _require_risk_supported(transport, full_name, config, request.risk) if request.risk else None
    duplicates = _duplicate_check(
        transport,
        full_name,
        request.title,
        request.search_terms,
        request.allow_duplicate_candidates,
    )
    payload, planned = _build_create_payload(
        transport, identity, config, request, status, risk_field
    )
    report = WriteReport(
        operation="issue.create",
        target=identity.repository,
        requested={
            "title": request.title,
            "status": status,
            "type": request.issue_type,
            "risk": request.risk,
            "labels": planned["labels"],
            "owner": request.owner,
            "parent": request.parent,
        },
        evidence={
            "authorization": authorization.to_dict(),
            "owner_contract": {
                "authenticated_actor": authorization.actor,
                "requested_owner": request.owner,
                "execution_owner_state": "new",
            },
            "duplicate_candidates": duplicates,
            "payload": _safe_payload(payload),
        },
        warnings=[],
    )
    if not request.owner:
        report.warnings.append(
            "no execution owner was assigned; the authenticated actor is not treated as an execution owner"
        )
    if duplicates.get("state") not in {"no_candidates"}:
        report.warnings.append(
            "duplicate candidate state is %s; semantic uniqueness remains a Skill judgment"
            % duplicates.get("state")
        )
    started_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    number: int | None = None
    candidate_pending = False
    try:
        response = transport.create_issue(*_split(full_name), payload)
    except DevflowError as exc:
        if exc.code != RESULT_UNKNOWN:
            raise
        report.warnings.append("create result is unknown; reconciling by remote read")
        reconciliation = _reconcile_create(
            transport, identity, request, authorization.actor, started_at
        )
        report.reconciliation = reconciliation
        report.evidence["create_error"] = exc.to_dict()
        if reconciliation.get("state") == "candidate":
            number = reconciliation["issue_number"]
            candidate_pending = True
        else:
            report.warnings.append(
                "create reconciliation is %s; no issue was confirmed" % reconciliation.get("state")
            )
            for item in _create_item_names(request, status, planned):
                report.mark_unverified(item)
            return report.to_dict()
    else:
        if isinstance(response, dict) and isinstance(response.get("number"), int):
            number = response["number"]
        else:
            report.warnings.append("create response has no issue number; reconciling by remote read")
            reconciliation = _reconcile_create(
                transport, identity, request, authorization.actor, started_at
            )
            report.reconciliation = reconciliation
            if reconciliation.get("state") == "candidate":
                number = reconciliation["issue_number"]
                candidate_pending = True
            else:
                report.warnings.append(
                    "create reconciliation is %s; no issue was confirmed" % reconciliation.get("state")
                )
                for item in _create_item_names(request, status, planned):
                    report.mark_unverified(item)
                return report.to_dict()
    if number is None:
        for item in _create_item_names(request, status, planned):
            report.mark_unverified(item)
        return report.to_dict()
    report.evidence["created_issue_number"] = number
    _verify_create(
        transport,
        identity,
        config,
        request,
        number,
        report,
        status,
        risk_field,
        planned["labels"],
    )
    if candidate_pending:
        report.reconciliation = report.reconciliation or {}
        report.reconciliation["candidate_verification"] = {
            "verified": list(report.verified),
            "failed": list(report.failed),
            "unverified": list(report.unverified),
        }
        report.warnings.append(
            "candidate issue #%d matches the search attributes, but this request has no reliable creation-attribution evidence; outcome remains unknown and is not retried"
            % number
        )
        for item in _create_item_names(request, status, planned):
            report.mark_unverified(item)
    return report.to_dict()


def _preflight_update_conflicts(
    issue: dict[str, Any],
    request: UpdateRequest,
    authenticated_actor: str | None,
) -> dict[str, Any]:
    if request.expect_updated_at and issue.get("updated_at") != request.expect_updated_at:
        raise DevflowError(
            CONFLICT,
            "issue changed after the pre-read; re-read before writing",
            {
                "expected_updated_at": request.expect_updated_at,
                "actual_updated_at": issue.get("updated_at"),
            },
        )
    if request.expect_body_sha256:
        actual = body_sha256(str(issue.get("body") or ""))
        if actual != request.expect_body_sha256:
            raise DevflowError(
                STALE_SNAPSHOT,
                "issue body changed after the pre-read; re-read before writing",
                {"expected_sha256": request.expect_body_sha256, "actual_sha256": actual},
            )
    assignees = _assignees(issue)
    if len(assignees) > 1:
        if not request.take_ownership:
            raise DevflowError(
                CONFLICT,
                "issue has multiple assignees; explicit ownership takeover is required",
                {"existing_assignees": assignees, "requested_owner": request.owner},
            )
        if not request.owner:
            raise DevflowError(
                POLICY_REFUSED,
                "ownership takeover of multiple assignees requires an explicit --owner",
                {"existing_assignees": assignees},
            )
        state = "takeover"
    elif len(assignees) == 1:
        existing = assignees[0]
        same_owner = existing.casefold() == (request.owner or "").casefold()
        actor_is_owner = (
            authenticated_actor is not None
            and existing.casefold() == authenticated_actor.casefold()
        )
        if request.owner:
            if same_owner and actor_is_owner:
                state = "self"
            elif same_owner and not request.take_ownership:
                raise DevflowError(
                    CONFLICT,
                    "naming the existing assignee does not make the authenticated actor its owner; explicit takeover is required",
                    {
                        "existing_assignees": assignees,
                        "requested_owner": request.owner,
                        "authenticated_actor": authenticated_actor,
                    },
                )
            elif not same_owner and not request.take_ownership:
                raise DevflowError(
                    CONFLICT,
                    "issue already has a different execution owner; pass explicit ownership takeover to change it",
                    {"existing_assignees": assignees, "requested_owner": request.owner},
                )
            else:
                state = "explicit_override" if same_owner else "takeover"
        elif authenticated_actor is None:
            raise DevflowError(
                CONFLICT,
                "issue has an execution owner but the authenticated actor is unknown",
                {"existing_assignees": assignees},
            )
        elif not actor_is_owner:
            raise DevflowError(
                CONFLICT,
                "issue is owned by another execution owner; explicit takeover or an explicit --owner is required",
                {"existing_assignees": assignees, "authenticated_actor": authenticated_actor},
            )
        else:
            state = "self"
    else:
        state = "none"
    return {
        "authenticated_actor": authenticated_actor,
        "assignees": assignees,
        "assignee": assignees[0] if len(assignees) == 1 else None,
        "requested_owner": request.owner,
        "take_ownership": request.take_ownership,
        "execution_owner_state": state,
        "identity_scope": "github_account",
        "session_lock_claimed": False,
        "handoff_contract": "Issue #4",
    }


def _build_update_plan(
    transport: Transport,
    identity: IdentityResult,
    config: ConfigResult,
    request: UpdateRequest,
    issue: dict[str, Any],
    current_labels: list[str],
    current_field_values: list[dict[str, Any]],
    current_blocked_by: list[int],
    current_sub_issues: list[int],
) -> dict[str, Any]:
    full_name = identity.repository["full_name"]
    authority = (config.effective or {}).get("lifecycle_authority")
    classification = (config.effective or {}).get("classification") or {}
    if request.title is not None and not request.title.strip():
        raise DevflowError(POLICY_REFUSED, "title must not be empty", {})
    if request.body is not None and request.snapshot is not None:
        raise DevflowError(
            POLICY_REFUSED,
            "body and snapshot updates are mutually exclusive",
            {"reason": "ambiguous_body_update"},
        )
    status = validate_status(request.status) if request.status else None
    risk = validate_risk(request.risk) if request.risk else None
    _validate_requested_labels(
        list(request.add_labels) + list(request.remove_labels),
        authority,
        classification.get("mode"),
        STATUS_TO_LABEL[status] if status and authority == "labels" else None,
        RISK_TO_LABEL[risk] if risk and classification.get("mode") == "labels" else None,
    )
    patch: dict[str, Any] = {}
    label_add: list[str] = []
    label_remove: list[str] = []
    field_values: list[dict[str, Any]] | None = None
    preserved_fields: list[int] = []
    items: list[str] = []

    if request.title is not None:
        patch["title"] = request.title
    final_body = None
    if request.body is not None:
        final_body = request.body
    elif request.snapshot is not None:
        final_body = replace_snapshot(str(issue.get("body") or ""), request.snapshot)
    if final_body is not None:
        patch["body"] = final_body
    if request.issue_type:
        _require_type_supported(transport, full_name, request.issue_type)
        patch["type"] = request.issue_type
    if request.owner:
        patch["assignees"] = [request.owner]

    if request.duplicate_of is not None and status != "Duplicate":
        raise DevflowError(
            POLICY_REFUSED,
            "duplicate_issue_id is only valid with Duplicate status",
            {"status": status},
        )
    if status:
        _require_status_supported(transport, full_name, config, status)
        if status == "Duplicate" and request.duplicate_of is None:
            raise DevflowError(
                POLICY_REFUSED,
                "Duplicate status requires an explicit duplicate issue reference",
                {"reason": "duplicate_issue_id_required"},
            )
        if status == "Duplicate" and request.duplicate_of == request.issue_number:
            raise DevflowError(
                POLICY_REFUSED,
                "an issue cannot be a duplicate of itself",
                {"issue": request.issue_number},
            )
        if authority == "native_status":
            patch["status"] = status
            if status == "Duplicate":
                patch["duplicate_issue_id"] = _resolve_issue_id(
                    transport, full_name, request.duplicate_of
                )
        else:
            transition = lifecycle_label_transition(current_labels, status)
            state = transition["state"]
            reason = transition["state_reason"]
            if state == "open" and issue.get("state") == "closed":
                reason = "reopened"
            patch["state"] = state
            if reason:
                patch["state_reason"] = reason
            if status == "Duplicate":
                patch["duplicate_issue_id"] = _resolve_issue_id(
                    transport, full_name, request.duplicate_of
                )
            label_add.extend(transition["add"])
            label_remove.extend(transition["remove"])

    risk_field = None
    if risk:
        if classification.get("mode") == "native_fields":
            risk_field = risk_field_definition(
                transport,
                *_split(full_name),
                classification.get("risk_field") or "Risk",
                classification.get("risk_options") or {},
            )
            option = classification["risk_options"][
                {"Lightweight": "lightweight", "Standard": "standard", "High-risk": "high"}[request.risk]
            ]
            field_values, preserved_fields = _field_write_plan(
                current_field_values, risk_field["id"], option
            )
        else:
            require_labels_exist(transport, full_name, [RISK_TO_LABEL[risk]])
            transition = risk_label_transition(current_labels, risk, "labels")
            label_add.extend(transition["add"])
            label_remove.extend(transition["remove"])

    if request.add_labels or request.remove_labels:
        require_labels_exist(transport, full_name, list(request.add_labels))
        label_add.extend(request.add_labels)
        label_remove.extend(request.remove_labels)

    dependency_add_ids = []
    dependency_remove_ids = []
    foreign_relationships: list[dict[str, Any]] = []
    no_op_items: list[str] = []
    for number in request.add_blocked_by:
        issue_id = _resolve_issue_id(transport, full_name, number)
        state = _relationship_state(current_blocked_by, full_name, number, issue_id)
        if state in {"unknown", "conflict"}:
            raise DevflowError(
                CAPABILITY_MISSING,
                "existing dependency identity is ambiguous; refusing to add a relationship",
                {"issue": number, "relation": "blocked_by"},
            )
        foreign_relationships.extend(_foreign_relationships(current_blocked_by, full_name, number, issue_id))
        if state == "match":
            no_op_items.append("blocked_by+:%d" % number)
        else:
            dependency_add_ids.append((number, issue_id))
    for number in request.remove_blocked_by:
        issue_id = _resolve_issue_id(transport, full_name, number)
        state = _relationship_state(current_blocked_by, full_name, number, issue_id)
        if state in {"unknown", "conflict"}:
            raise DevflowError(
                CAPABILITY_MISSING,
                "existing dependency identity is ambiguous; refusing to remove a relationship",
                {"issue": number, "relation": "blocked_by"},
            )
        foreign_relationships.extend(_foreign_relationships(current_blocked_by, full_name, number, issue_id))
        if state == "match":
            dependency_remove_ids.append((number, issue_id))
        else:
            no_op_items.append("blocked_by-:%d" % number)
    sub_add_ids = []
    sub_remove_ids = []
    for number in request.add_sub_issues:
        issue_id = _resolve_issue_id(transport, full_name, number)
        state = _relationship_state(current_sub_issues, full_name, number, issue_id)
        if state in {"unknown", "conflict"}:
            raise DevflowError(
                CAPABILITY_MISSING,
                "existing sub-issue identity is ambiguous; refusing to add a relationship",
                {"issue": number, "relation": "sub_issues"},
            )
        foreign_relationships.extend(_foreign_relationships(current_sub_issues, full_name, number, issue_id))
        if state == "match":
            no_op_items.append("sub_issue+:%d" % number)
        else:
            sub_add_ids.append((number, issue_id))
    for number in request.remove_sub_issues:
        issue_id = _resolve_issue_id(transport, full_name, number)
        state = _relationship_state(current_sub_issues, full_name, number, issue_id)
        if state in {"unknown", "conflict"}:
            raise DevflowError(
                CAPABILITY_MISSING,
                "existing sub-issue identity is ambiguous; refusing to remove a relationship",
                {"issue": number, "relation": "sub_issues"},
            )
        foreign_relationships.extend(_foreign_relationships(current_sub_issues, full_name, number, issue_id))
        if state == "match":
            sub_remove_ids.append((number, issue_id))
        else:
            no_op_items.append("sub_issue-:%d" % number)

    current_label_set = _casefold_set(current_labels)
    label_add = sorted(
        {
            label
            for label in label_add
            if label.casefold() not in current_label_set and label not in label_remove
        }
    )
    label_remove = sorted(
        {label for label in label_remove if label.casefold() in current_label_set}
    )

    return {
        "patch": patch,
        "final_body": final_body,
        "status": status,
        "label_add": label_add,
        "label_remove": label_remove,
        "field_values": field_values,
        "preserved_fields": preserved_fields,
        "pre_field_values": current_field_values,
        "risk_field": risk_field,
        "dependency_add_ids": dependency_add_ids,
        "dependency_remove_ids": dependency_remove_ids,
        "sub_add_ids": sub_add_ids,
        "sub_remove_ids": sub_remove_ids,
        "foreign_relationships": foreign_relationships,
        "no_op_items": no_op_items,
        "items": items,
    }


def _record_operation_error(report: WriteReport, item: str, exc: DevflowError) -> None:
    report.evidence.setdefault("errors", []).append({"item": item, "error": exc.to_dict()})
    if exc.code == RESULT_UNKNOWN:
        report.evidence.setdefault("unknown_operations", []).append(item)
    else:
        report.evidence.setdefault("failed_operations", []).append(item)


def _patch_items(plan: dict[str, Any], request: UpdateRequest) -> list[str]:
    items: list[str] = []
    if request.title is not None:
        items.append("title")
    if plan.get("final_body") is not None:
        items.append("body")
    if plan.get("status") is not None:
        items.extend(["status", "state"])
        if plan["status"] == "Duplicate":
            items.append("duplicate_reference")
    if request.issue_type:
        items.append("type")
    if request.owner:
        items.append("owner")
    return items


def _build_write_steps(
    transport: Transport,
    identity: IdentityResult,
    request: UpdateRequest,
    plan: dict[str, Any],
) -> list[dict[str, Any]]:
    owner, name = _split(identity.repository["full_name"])
    number = request.issue_number
    steps: list[dict[str, Any]] = []
    if plan["patch"]:
        steps.append(
            {
                "name": "patch",
                "items": _patch_items(plan, request),
                "run": lambda: transport.update_issue(owner, name, number, plan["patch"]),
            }
        )
    if plan["field_values"] is not None:
        steps.append(
            {
                "name": "fields",
                "items": ["risk"]
                + ["fields_preserved:%d" % item for item in plan["preserved_fields"]],
                "run": lambda: transport.set_issue_field_values(
                    owner, name, number, plan["field_values"]
                ),
            }
        )
    if plan["label_add"]:
        steps.append(
            {
                "name": "labels_add",
                "items": ["label+:%s" % label for label in plan["label_add"]],
                "run": lambda: transport.add_labels(owner, name, number, plan["label_add"]),
            }
        )
    for label in plan["label_remove"]:
        steps.append(
            {
                "name": "label_remove:%s" % label,
                "items": ["label-:%s" % label],
                "run": lambda label=label: transport.remove_label(owner, name, number, label),
            }
        )
    for number_value, issue_id in plan["dependency_add_ids"]:
        steps.append(
            {
                "name": "blocked_by+:%d" % number_value,
                "items": ["blocked_by+:%d" % number_value],
                "run": lambda issue_id=issue_id: transport.add_blocked_by(
                    owner, name, number, issue_id
                ),
            }
        )
    for number_value, issue_id in plan["dependency_remove_ids"]:
        steps.append(
            {
                "name": "blocked_by-:%d" % number_value,
                "items": ["blocked_by-:%d" % number_value],
                "run": lambda issue_id=issue_id: transport.remove_blocked_by(
                    owner, name, number, issue_id
                ),
            }
        )
    for number_value, issue_id in plan["sub_add_ids"]:
        steps.append(
            {
                "name": "sub_issue+:%d" % number_value,
                "items": ["sub_issue+:%d" % number_value],
                "run": lambda issue_id=issue_id: transport.add_sub_issue(
                    owner, name, number, issue_id
                ),
            }
        )
    for number_value, issue_id in plan["sub_remove_ids"]:
        steps.append(
            {
                "name": "sub_issue-:%d" % number_value,
                "items": ["sub_issue-:%d" % number_value],
                "run": lambda issue_id=issue_id: transport.remove_sub_issue(
                    owner, name, number, issue_id
                ),
            }
        )
    return steps


def _verify_update(
    transport: Transport,
    identity: IdentityResult,
    config: ConfigResult,
    request: UpdateRequest,
    issue: dict[str, Any],
    report: WriteReport,
    plan: dict[str, Any],
    attempted: set[str],
) -> None:
    full_name = identity.repository["full_name"]
    number = request.issue_number
    post: dict[str, Any] | None = None
    try:
        post = read_issue(transport, full_name, number)
    except DevflowError as exc:
        report.warnings.append("post-write issue read failed: %s" % exc.code)
    if post is not None:
        report.evidence["issue"] = {
            "number": post.get("number"),
            "state": post.get("state"),
            "status": _status_name(post),
            "type": _type_name(post),
            "updated_at": post.get("updated_at"),
            "html_url": post.get("html_url"),
        }
    try:
        labels, labels_complete = _read_labels(transport, full_name, number)
    except DevflowError:
        labels, labels_complete = [], False

    def verify_bool(item: str, expected: bool, complete: bool = True) -> None:
        if not complete:
            report.mark_unverified(item)
        elif expected:
            report.mark_verified(item)
        else:
            report.mark_failed(item)

    if request.title is not None:
        verify_bool("title", post is not None and post.get("title") == request.title, post is not None)
    if plan["final_body"] is not None:
        verify_bool(
            "body",
            post is not None and post.get("body") == plan["final_body"],
            post is not None,
        )
    status = plan["status"]
    authority = (config.effective or {}).get("lifecycle_authority")
    owner, name = _split(full_name)
    if status is not None:
        if authority == "native_status":
            verify_bool("status", post is not None and _status_name(post) == status, post is not None)
        else:
            target = STATUS_TO_LABEL[status]
            lifecycle_labels = [label for label in labels if label in STATUS_TO_LABEL.values()]
            verify_bool(
                "status",
                labels_complete and lifecycle_labels == [target],
                labels_complete,
            )
        expected_state, _reason = status_state(status)
        verify_bool(
            "state",
            post is not None and post.get("state") == expected_state,
            post is not None,
        )
        if authority == "native_status" and "status" not in report.verified:
            report.mark_failed("state")
        if status == "Duplicate" and request.duplicate_of is not None:
            try:
                duplicate = transport.issue_duplicate_of(owner, name, number)
            except DevflowError:
                report.mark_unverified("duplicate_reference")
            else:
                if duplicate is None:
                    report.mark_unverified("duplicate_reference")
                else:
                    verify_bool(
                        "duplicate_reference",
                        isinstance(duplicate, dict)
                        and duplicate.get("number") == request.duplicate_of,
                        True,
                    )
    if request.issue_type:
        verify_bool("type", post is not None and _type_name(post) == request.issue_type, post is not None)
    if request.owner:
        verify_bool("owner", post is not None and request.owner in _assignees(post), post is not None)
    for label in plan["label_add"]:
        verify_bool("label+:%s" % label, labels_complete and _has_label(labels, label), labels_complete)
    for label in plan["label_remove"]:
        verify_bool(
            "label-:%s" % label,
            labels_complete and not _has_label(labels, label),
            labels_complete,
        )
    if request.risk:
        classification = (config.effective or {})["classification"]
        if classification["mode"] == "native_fields":
            try:
                values, complete = _read_field_values(transport, full_name, number)
                actual_values = _field_values_by_id(values)
                pre_values = _field_values_by_id(plan.get("pre_field_values") or [])
                option = classification["risk_options"][
                    {"Lightweight": "lightweight", "Standard": "standard", "High-risk": "high"}[request.risk]
                ]
                field_id = plan["risk_field"]["id"]
                verify_bool("risk", actual_values.get(field_id) == option, complete)
                preservation: dict[str, Any] = {}
                for preserved_id in plan["preserved_fields"]:
                    present = preserved_id in actual_values
                    unchanged = present and actual_values.get(preserved_id) == pre_values.get(preserved_id)
                    verify_bool("fields_preserved:%d" % preserved_id, unchanged, complete)
                    preservation[str(preserved_id)] = {
                        "present": present,
                        "unchanged": unchanged,
                    }
                report.evidence["field_preservation"] = preservation
                if any(not item["unchanged"] for item in preservation.values()):
                    report.warnings.append(
                        "an unrelated issue field was lost or changed concurrently; the durable boundary is reported, not repaired"
                    )
            except DevflowError:
                report.mark_unverified("risk")
        else:
            target = RISK_TO_LABEL[request.risk]
            risk_labels = [label for label in labels if label in RISK_LABELS]
            verify_bool("risk", labels_complete and risk_labels == [target], labels_complete)
    try:
        blocked_by, dependencies_complete = _relationship_entries(
            transport, full_name, number, "dependencies/blocked_by"
        )
    except DevflowError:
        blocked_by, dependencies_complete = [], False
    for number_value, issue_id in plan["dependency_add_ids"]:
        state = _relationship_state(blocked_by, full_name, number_value, issue_id)
        if state == "match":
            verify_bool("blocked_by+:%d" % number_value, True, dependencies_complete)
        elif state in {"unknown", "conflict"}:
            report.mark_unverified("blocked_by+:%d" % number_value)
        else:
            verify_bool("blocked_by+:%d" % number_value, False, dependencies_complete)
    for number_value, issue_id in plan["dependency_remove_ids"]:
        state = _relationship_state(blocked_by, full_name, number_value, issue_id)
        if state == "match":
            verify_bool("blocked_by-:%d" % number_value, False, dependencies_complete)
        elif state in {"absorbed", "absent", "foreign"}:
            verify_bool("blocked_by-:%d" % number_value, True, dependencies_complete)
        else:
            report.mark_unverified("blocked_by-:%d" % number_value)
    try:
        children, sub_complete = _relationship_entries(transport, full_name, number, "sub_issues")
    except DevflowError:
        children, sub_complete = [], False
    for number_value, issue_id in plan["sub_add_ids"]:
        state = _relationship_state(children, full_name, number_value, issue_id)
        if state == "match":
            verify_bool("sub_issue+:%d" % number_value, True, sub_complete)
        elif state in {"unknown", "conflict"}:
            report.mark_unverified("sub_issue+:%d" % number_value)
        else:
            verify_bool("sub_issue+:%d" % number_value, False, sub_complete)
    for number_value, issue_id in plan["sub_remove_ids"]:
        state = _relationship_state(children, full_name, number_value, issue_id)
        if state == "match":
            verify_bool("sub_issue-:%d" % number_value, False, sub_complete)
        elif state in {"absent", "foreign"}:
            verify_bool("sub_issue-:%d" % number_value, True, sub_complete)
        else:
            report.mark_unverified("sub_issue-:%d" % number_value)
    if plan.get("foreign_relationships"):
        report.evidence["foreign_relationships"] = plan["foreign_relationships"]
        report.warnings.append(
            "same-number relationships from another repository were observed and are not treated as local relationships"
        )


def _required_update_permission(request: UpdateRequest, config: ConfigResult) -> str:
    categories: list[str] = []
    if any(
        [
            request.title is not None,
            request.body is not None,
            request.snapshot is not None,
            request.owner is not None,
            request.duplicate_of is not None,
        ]
    ):
        categories.append("issue_write")
    if request.issue_type is not None:
        categories.append("type")
    if request.risk is not None:
        mode = (config.effective or {}).get("classification", {}).get("mode")
        categories.append("fields" if mode == "native_fields" else "labels")
    if request.add_labels or request.remove_labels:
        categories.append("labels")
    if (
        request.add_blocked_by
        or request.remove_blocked_by
        or request.add_sub_issues
        or request.remove_sub_issues
    ):
        categories.append("relationship")
    if categories:
        for candidate in ("issue_write", "relationship", "labels", "fields", "type"):
            if candidate in categories:
                return candidate
        return "issue_write"
    return "status"

def update_issue(
    transport: Transport,
    identity: IdentityResult,
    config: ConfigResult,
    request: UpdateRequest,
) -> dict[str, Any]:
    authorization = preflight_write(
        transport,
        identity,
        config,
        request.authorized,
        _required_update_permission(request, config),
    )
    full_name = identity.repository["full_name"]
    issue = read_issue(transport, full_name, request.issue_number)
    owner_contract = _preflight_update_conflicts(issue, request, authorization.actor)
    try:
        current_labels, labels_complete = _read_labels(transport, full_name, request.issue_number)
    except DevflowError as exc:
        raise DevflowError(
            CAPABILITY_MISSING,
            "cannot read current labels before writing",
            {"cause": exc.to_dict()},
        ) from exc
    if not labels_complete:
        raise DevflowError(
            CAPABILITY_MISSING,
            "label list is incomplete; refusing to modify labels without a complete pre-read",
            {"issue": request.issue_number},
        )
    try:
        current_field_values, _ = _read_field_values(transport, full_name, request.issue_number)
    except DevflowError as exc:
        if request.risk:
            raise DevflowError(
                CAPABILITY_MISSING,
                "cannot read current issue field values before writing",
                {"cause": exc.to_dict()},
            ) from exc
        current_field_values = []
    if request.add_blocked_by or request.remove_blocked_by:
        try:
            current_blocked_by, complete = _relationship_entries(
                transport, full_name, request.issue_number, "dependencies/blocked_by"
            )
        except DevflowError as exc:
            raise DevflowError(
                CAPABILITY_MISSING,
                "cannot read current dependencies before writing",
                {"cause": exc.to_dict()},
            ) from exc
        if not complete:
            raise DevflowError(
                CAPABILITY_MISSING,
                "dependency list is incomplete; refusing to modify dependencies without a complete pre-read",
                {"issue": request.issue_number},
            )
    else:
        current_blocked_by = []
    if request.add_sub_issues or request.remove_sub_issues:
        try:
            current_sub_issues, complete = _relationship_entries(
                transport, full_name, request.issue_number, "sub_issues"
            )
        except DevflowError as exc:
            raise DevflowError(
                CAPABILITY_MISSING,
                "cannot read current sub-issues before writing",
                {"cause": exc.to_dict()},
            ) from exc
        if not complete:
            raise DevflowError(
                CAPABILITY_MISSING,
                "sub-issue list is incomplete; refusing to modify sub-issues without a complete pre-read",
                {"issue": request.issue_number},
            )
    else:
        current_sub_issues = []
    plan = _build_update_plan(
        transport,
        identity,
        config,
        request,
        issue,
        current_labels,
        current_field_values,
        current_blocked_by,
        current_sub_issues,
    )
    if not any(
        [
            plan["patch"],
            plan["label_add"],
            plan["label_remove"],
            plan["field_values"],
            plan["dependency_add_ids"],
            plan["dependency_remove_ids"],
            plan["sub_add_ids"],
            plan["sub_remove_ids"],
            plan["no_op_items"],
        ]
    ):
        raise DevflowError(POLICY_REFUSED, "no update was requested", {})
    report = WriteReport(
        operation="issue.update",
        target=identity.repository,
        requested={
            "issue": request.issue_number,
            "patch": _safe_payload(plan["patch"]),
            "label_add": plan["label_add"],
            "label_remove": plan["label_remove"],
            "field_values": plan["field_values"],
            "add_blocked_by": request.add_blocked_by,
            "remove_blocked_by": request.remove_blocked_by,
            "add_sub_issues": request.add_sub_issues,
            "remove_sub_issues": request.remove_sub_issues,
        },
        evidence={
            "authorization": authorization.to_dict(),
            "owner_contract": owner_contract,
            "pre_read": {
                "updated_at": issue.get("updated_at"),
                "body_sha256": body_sha256(str(issue.get("body") or "")),
                "state": issue.get("state"),
                "status": _status_name(issue),
                "type": _type_name(issue),
                "labels": current_labels,
            },
        },
    )
    if plan["status"] == "Done":
        report.warnings.append(
            "Done is a tracker lifecycle state, not engineering review, validation, integration, or release acceptance"
        )
    if request.expect_updated_at:
        report.evidence["conflict_control"] = {
            "expect_updated_at": request.expect_updated_at,
            "matched": True,
        }
    if request.expect_body_sha256:
        report.evidence["conflict_control"] = {
            **report.evidence.get("conflict_control", {}),
            "expect_body_sha256": request.expect_body_sha256,
            "body_matched": True,
        }
    steps = _build_write_steps(transport, identity, request, plan)
    attempted: set[str] = set()
    definite_failed_steps: list[dict[str, Any]] = []
    stopped_at: str | None = None
    for step in steps:
        attempted.add(step["name"])
        try:
            step["run"]()
        except DevflowError as exc:
            _record_operation_error(report, step["name"], exc)
            stopped_at = step["name"]
            if exc.code != RESULT_UNKNOWN:
                definite_failed_steps.append(step)
            break
    _verify_update(transport, identity, config, request, issue, report, plan, attempted)
    for item in plan["no_op_items"]:
        report.mark_verified(item)
    already_satisfied: list[dict[str, Any]] = []
    for step in definite_failed_steps:
        items = step["items"]
        if items and all(item in report.verified for item in items):
            already_satisfied.append(
                {
                    "operation": step["name"],
                    "items": items,
                    "reason": "target_state_already_satisfied",
                }
            )
            continue
        for item in items:
            if item not in report.verified:
                report.mark_failed(item)
    if already_satisfied:
        report.evidence["already_satisfied"] = already_satisfied
        report.warnings.append(
            "the attempted write did not produce a new effect, but the target state was already satisfied"
        )
    for step in steps:
        if step["name"] not in attempted:
            for item in step["items"]:
                report.mark_not_attempted(item)
    if plan["status"] is not None and (config.effective or {}).get("lifecycle_authority") == "labels":
        labels_attempted = (
            (not plan["label_add"] or "labels_add" in attempted)
            and all("label_remove:%s" % label in attempted for label in plan["label_remove"])
        )
        if not labels_attempted:
            report.mark_not_attempted("status")
            if "patch" not in attempted:
                report.mark_not_attempted("state")
    report.evidence["steps"] = {
        "attempted": sorted(attempted),
        "stopped_at": stopped_at,
        "total": len(steps),
    }
    return report.to_dict()
