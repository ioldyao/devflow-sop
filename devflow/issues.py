"""Authorized issue create/update with pre-read, post-read, and reconciliation.

The executor is deliberately narrow: explicit operations, validated payloads,
a pre-write read, a post-write read, and a durable-boundary report. GitHub
issue metadata has no compare-and-swap, so this module never claims atomic
prevention of concurrent writes.
"""

from __future__ import annotations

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
    data = transport.rest_get("%s/issue-field-values" % _issue_path(full_name, number))
    if not isinstance(data, list):
        raise DevflowError(CAPABILITY_MISSING, "issue field values response is malformed", {})
    return [item for item in data if isinstance(item, dict)], True


def _relationship_numbers(
    transport: Transport, full_name: str, number: int, relation: str
) -> tuple[list[int], bool]:
    paginated = transport.rest_list("%s/%s" % (_issue_path(full_name, number), relation))
    numbers = []
    for item in paginated.items:
        if isinstance(item, dict) and isinstance(item.get("number"), int):
            numbers.append(item["number"])
    return numbers, paginated.complete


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
    issue_type = issue.get("issue_type")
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


def _merge_field_values(
    current: list[dict[str, Any]], field_id: int, value: str
) -> tuple[list[dict[str, Any]], list[int]]:
    preserved: list[int] = []
    merged: list[dict[str, Any]] = []
    replaced = False
    for item in current:
        current_id = item.get("issue_field_id", item.get("field_id"))
        if current_id == field_id:
            merged.append({"field_id": field_id, "value": value})
            replaced = True
        else:
            raw_value = _field_value(item)
            if not isinstance(current_id, int) or isinstance(current_id, bool) or raw_value is None:
                raise DevflowError(
                    CAPABILITY_MISSING,
                    "existing issue field value cannot be preserved safely",
                    {"field": item.get("issue_field_name"), "field_id": current_id},
                )
            merged.append({"field_id": current_id, "value": raw_value})
            preserved.append(current_id)
    if not replaced:
        merged.append({"field_id": field_id, "value": value})
    return merged, preserved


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
            {"q": query, "sort": "created", "order": "desc", "per_page": 10},
        )
    except DevflowError as exc:
        return {"state": "unavailable", "query": query, "error": exc.to_dict()}
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        return {"state": "unavailable", "query": query, "error": {"code": "PARSE_ERROR"}}
    matches = [
        item
        for item in data["items"]
        if isinstance(item, dict) and item.get("title") == request.title and isinstance(item.get("number"), int)
    ]
    if len(matches) == 1:
        return {"state": "matched", "query": query, "issue_number": matches[0]["number"]}
    if len(matches) > 1:
        return {
            "state": "ambiguous",
            "query": query,
            "candidates": [item.get("number") for item in matches],
        }
    return {"state": "not_found", "query": query}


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
        for item in ["title", "body", "status", "type", "risk", "owner", "parent"]:
            report.mark_unverified(item)
        for label in expected_labels:
            report.mark_unverified("label:%s" % label)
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
            children, complete = _relationship_numbers(transport, full_name, request.parent, "sub_issues")
        except DevflowError:
            report.mark_unverified("parent")
        else:
            if complete and number in children:
                report.mark_verified("parent")
            elif complete:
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
            "duplicate_candidates": duplicates,
            "payload": _safe_payload(payload),
        },
        warnings=[],
    )
    if duplicates.get("state") not in {"no_candidates"}:
        report.warnings.append(
            "duplicate candidate state is %s; semantic uniqueness remains a Skill judgment"
            % duplicates.get("state")
        )
    started_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    number: int | None = None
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
        if reconciliation.get("state") == "matched":
            number = reconciliation["issue_number"]
        else:
            for item in ["title", "body", "status", "type", "risk", "owner", "parent"]:
                report.mark_unverified(item)
            for label in planned["labels"]:
                report.mark_unverified("label:%s" % label)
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
            if reconciliation.get("state") == "matched":
                number = reconciliation["issue_number"]
            else:
                for item in ["title", "body", "status", "type", "risk", "owner", "parent"]:
                    report.mark_unverified(item)
                for label in planned["labels"]:
                    report.mark_unverified("label:%s" % label)
                return report.to_dict()
    if number is None:
        for item in ["title", "body", "status", "type", "risk", "owner", "parent"]:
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
    return report.to_dict()


def _preflight_update_conflicts(
    issue: dict[str, Any],
    request: UpdateRequest,
) -> None:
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
    if request.owner:
        existing = _assignees(issue)
        if existing and request.owner not in existing and not request.take_ownership:
            raise DevflowError(
                CONFLICT,
                "issue already has a different execution owner; pass explicit ownership takeover to change it",
                {"existing_assignees": existing, "requested_owner": request.owner},
            )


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
            field_values, preserved_fields = _merge_field_values(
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
    for number in request.add_blocked_by:
        if number not in current_blocked_by:
            dependency_add_ids.append((number, _resolve_issue_id(transport, full_name, number)))
    for number in request.remove_blocked_by:
        if number in current_blocked_by:
            dependency_remove_ids.append((number, _resolve_issue_id(transport, full_name, number)))
    sub_add_ids = []
    sub_remove_ids = []
    for number in request.add_sub_issues:
        if number not in current_sub_issues:
            sub_add_ids.append((number, _resolve_issue_id(transport, full_name, number)))
    for number in request.remove_sub_issues:
        if number in current_sub_issues:
            sub_remove_ids.append((number, _resolve_issue_id(transport, full_name, number)))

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
        "items": items,
    }


def _record_operation_error(report: WriteReport, item: str, exc: DevflowError) -> None:
    report.evidence.setdefault("errors", []).append({"item": item, "error": exc.to_dict()})
    if exc.code == RESULT_UNKNOWN:
        report.evidence.setdefault("unknown_operations", []).append(item)
        return
    report.mark_failed(item)


def _verify_update(
    transport: Transport,
    identity: IdentityResult,
    config: ConfigResult,
    request: UpdateRequest,
    issue: dict[str, Any],
    report: WriteReport,
    plan: dict[str, Any],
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
                for preserved_id in plan["preserved_fields"]:
                    verify_bool(
                        "fields_preserved:%d" % preserved_id,
                        actual_values.get(preserved_id) == pre_values.get(preserved_id),
                        complete,
                    )
            except DevflowError:
                report.mark_unverified("risk")
        else:
            target = RISK_TO_LABEL[request.risk]
            risk_labels = [label for label in labels if label in RISK_LABELS]
            verify_bool("risk", labels_complete and risk_labels == [target], labels_complete)
    try:
        blocked_by, dependencies_complete = _relationship_numbers(
            transport, full_name, number, "dependencies/blocked_by"
        )
    except DevflowError:
        blocked_by, dependencies_complete = [], False
    for number_value, _issue_id in plan["dependency_add_ids"]:
        verify_bool(
            "blocked_by+:%d" % number_value,
            number_value in blocked_by,
            dependencies_complete,
        )
    for number_value, _issue_id in plan["dependency_remove_ids"]:
        verify_bool(
            "blocked_by-:%d" % number_value,
            number_value not in blocked_by,
            dependencies_complete,
        )
    try:
        children, sub_complete = _relationship_numbers(transport, full_name, number, "sub_issues")
    except DevflowError:
        children, sub_complete = [], False
    for number_value, _issue_id in plan["sub_add_ids"]:
        verify_bool("sub_issue+:%d" % number_value, number_value in children, sub_complete)
    for number_value, _issue_id in plan["sub_remove_ids"]:
        verify_bool("sub_issue-:%d" % number_value, number_value not in children, sub_complete)


def _required_update_permission(request: UpdateRequest) -> str:
    has_non_status = any(
        [
            request.title is not None,
            request.body is not None,
            request.snapshot is not None,
            request.issue_type is not None,
            request.risk is not None,
            request.add_labels,
            request.remove_labels,
            request.owner is not None,
            request.duplicate_of is not None,
            request.add_blocked_by,
            request.remove_blocked_by,
            request.add_sub_issues,
            request.remove_sub_issues,
        ]
    )
    if request.status is not None and not has_non_status:
        return "status"
    return "issue_write"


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
        _required_update_permission(request),
    )
    full_name = identity.repository["full_name"]
    issue = read_issue(transport, full_name, request.issue_number)
    _preflight_update_conflicts(issue, request)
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
            current_blocked_by, complete = _relationship_numbers(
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
            current_sub_issues, complete = _relationship_numbers(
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
    owner, name = _split(full_name)
    if plan["patch"]:
        try:
            transport.update_issue(owner, name, request.issue_number, plan["patch"])
        except DevflowError as exc:
            _record_operation_error(report, "patch", exc)
    if plan["field_values"] is not None:
        try:
            transport.set_issue_field_values(
                owner, name, request.issue_number, plan["field_values"], replace=True
            )
        except DevflowError as exc:
            _record_operation_error(report, "field_values", exc)
    if plan["label_add"]:
        try:
            transport.add_labels(owner, name, request.issue_number, plan["label_add"])
        except DevflowError as exc:
            _record_operation_error(report, "labels_add", exc)
    for label in plan["label_remove"]:
        try:
            transport.remove_label(owner, name, request.issue_number, label)
        except DevflowError as exc:
            _record_operation_error(report, "label_remove:%s" % label, exc)
    for number_value, issue_id in plan["dependency_add_ids"]:
        try:
            transport.add_blocked_by(owner, name, request.issue_number, issue_id)
        except DevflowError as exc:
            _record_operation_error(report, "blocked_by+:%d" % number_value, exc)
    for number_value, issue_id in plan["dependency_remove_ids"]:
        try:
            transport.remove_blocked_by(owner, name, request.issue_number, issue_id)
        except DevflowError as exc:
            _record_operation_error(report, "blocked_by-:%d" % number_value, exc)
    for number_value, issue_id in plan["sub_add_ids"]:
        try:
            transport.add_sub_issue(owner, name, request.issue_number, issue_id)
        except DevflowError as exc:
            _record_operation_error(report, "sub_issue+:%d" % number_value, exc)
    for number_value, issue_id in plan["sub_remove_ids"]:
        try:
            transport.remove_sub_issue(owner, name, request.issue_number, issue_id)
        except DevflowError as exc:
            _record_operation_error(report, "sub_issue-:%d" % number_value, exc)
    _verify_update(transport, identity, config, request, issue, report, plan)
    return report.to_dict()
