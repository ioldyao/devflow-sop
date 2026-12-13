"""Read-only capability discovery and authority/display reporting."""

from __future__ import annotations

from typing import Any, Callable

from .config import ConfigResult
from .errors import (
    AUTH_MISSING,
    NOT_FOUND,
    OFFLINE,
    PARSE_ERROR,
    PERMISSION_DENIED,
    RATE_LIMITED,
    TEMPORARILY_UNAVAILABLE,
    DevflowError,
)
from .identity import IdentityResult
from .transport import AuthEvidence, Transport


def _permission(resource: str, operation: str, state: str, status: int | None = None, evidence: str = "") -> dict[str, Any]:
    return {
        "resource": resource,
        "operation": operation,
        "state": state,
        "http_status": status,
        "evidence": evidence,
    }


def _map_error(exc: DevflowError, feature_name: str) -> tuple[str, str, int | None, str | None]:
    status = exc.detail.get("status") if isinstance(exc.detail, dict) else None
    if exc.code in {AUTH_MISSING, PERMISSION_DENIED}:
        return "unauthorized", "denied", status, "permission or scope evidence is insufficient"
    if exc.code in {RATE_LIMITED, TEMPORARILY_UNAVAILABLE, OFFLINE}:
        return "temporarily_unavailable", "unknown", status, "temporary API failure"
    if exc.code == NOT_FOUND:
        if feature_name in {"planning_statuses", "issue_types"}:
            return "unsupported", "unknown", status, "documented feature endpoint is unavailable"
        return "unknown", "unknown", status, "HTTP 404 cannot distinguish missing, not visible, unsupported, or insufficient evidence"
    if exc.code == PARSE_ERROR:
        return "unknown", "unknown", status, "response could not be interpreted"
    return "unknown", "unknown", status, "capability evidence is insufficient"


def _capability(
    transport: Transport,
    resource: str,
    operation: str,
    probe: Callable[[], tuple[int | None, str, bool, bool]],
    feature_name: str,
) -> dict[str, Any]:
    try:
        count, evidence, complete, truncated = probe()
        return {
            "state": "supported",
            "evidence": evidence,
            "permission": _permission(resource, operation, "granted", 200, evidence),
            "count": count,
            "complete": complete,
            "truncated": truncated,
        }
    except DevflowError as exc:
        state, permission_state, status, reason = _map_error(exc, feature_name)
        return {
            "state": state,
            "evidence": "%s: %s%s" % (exc.code, exc.message, "; %s" % reason if reason else ""),
            "permission": _permission(resource, operation, permission_state, status, exc.code),
            "count": None,
            "complete": False,
            "truncated": False,
            "error": exc.to_dict(),
        }


def discover_capabilities(
    transport: Transport,
    identity: IdentityResult,
    config: ConfigResult,
    sample_issue: int | None = None,
) -> dict[str, Any]:
    repository = identity.repository
    full_name = repository["full_name"]
    owner, name = full_name.split("/", 1)

    try:
        auth: AuthEvidence | None = transport.auth_evidence()
        auth_error = None
    except DevflowError as exc:
        auth = None
        auth_error = exc.to_dict()

    def planning_statuses() -> tuple[int | None, str, bool, bool]:
        data = transport.rest_get("/repos/%s/planning-statuses" % full_name)
        if not isinstance(data, list):
            raise DevflowError(PARSE_ERROR, "planning-statuses did not return a list", {})
        return len(data), "HTTP 200; %d statuses" % len(data), True, False

    def issue_types() -> tuple[int | None, str, bool, bool]:
        data = transport.rest_get("/repos/%s/issue-types" % full_name)
        if not isinstance(data, list):
            raise DevflowError(PARSE_ERROR, "issue-types did not return a list", {})
        return len(data), "HTTP 200; %d types" % len(data), True, False

    def issue_fields() -> tuple[int | None, str, bool, bool]:
        data = transport.issue_fields(owner, name)
        fields = (data.get("repository") or {}).get("issueFields") or {}
        total = fields.get("totalCount")
        if not isinstance(total, int):
            raise DevflowError(PARSE_ERROR, "issueFields totalCount missing", {})
        return total, "GraphQL HTTP 200; %d fields" % total, total <= 100, total > 100

    def labels() -> tuple[int | None, str, bool, bool]:
        page = transport.rest_list("/repos/%s/labels" % full_name, max_pages=1, per_page=100)
        return len(page.items), "HTTP 200; %d labels on first page" % len(page.items), page.complete, page.truncated

    def sub_issues() -> tuple[int | None, str, bool, bool]:
        if sample_issue is None:
            raise DevflowError(PARSE_ERROR, "no sample issue for sub-issue probe", {"probe": "not_run"})
        page = transport.rest_list(
            "/repos/%s/issues/%d/sub_issues" % (full_name, sample_issue),
            max_pages=5,
            per_page=100,
        )
        return len(page.items), "HTTP 200; %d sub-issues" % len(page.items), page.complete, page.truncated

    def dependencies() -> tuple[int | None, str, bool, bool]:
        if sample_issue is None:
            raise DevflowError(PARSE_ERROR, "no sample issue for dependency probe", {"probe": "not_run"})
        blocked = transport.rest_list(
            "/repos/%s/issues/%d/dependencies/blocked_by" % (full_name, sample_issue),
            max_pages=5,
            per_page=100,
        )
        blocking = transport.rest_list(
            "/repos/%s/issues/%d/dependencies/blocking" % (full_name, sample_issue),
            max_pages=5,
            per_page=100,
        )
        count = len(blocked.items) + len(blocking.items)
        complete = blocked.complete and blocking.complete
        truncated = blocked.truncated or blocking.truncated
        return count, "HTTP 200; %d blocked_by, %d blocking" % (len(blocked.items), len(blocking.items)), complete, truncated

    def projects() -> tuple[int | None, str, bool, bool]:
        data = transport.projects(owner, name)
        project_data = (data.get("repository") or {}).get("projectsV2") or {}
        total = project_data.get("totalCount")
        if not isinstance(total, int):
            raise DevflowError(PARSE_ERROR, "projectsV2 totalCount missing", {})
        return total, "GraphQL HTTP 200; %d projects" % total, True, False

    feature_probes = {
        "planning_statuses": ("repository planning statuses", "read", planning_statuses),
        "issue_types": ("repository issue types", "read", issue_types),
        "issue_fields": ("repository issue fields", "read", issue_fields),
        "labels": ("repository labels", "read", labels),
        "sub_issues": ("issue sub-issues", "read", sub_issues),
        "dependencies": ("issue dependencies", "read", dependencies),
        "projects": ("repository projects", "read", projects),
    }
    features: dict[str, Any] = {}
    for feature_name, (resource, operation, probe) in feature_probes.items():
        features[feature_name] = _capability(transport, resource, operation, probe, feature_name)

    if sample_issue is None:
        features["sub_issues"] = {
            "state": "unknown",
            "evidence": "not probed; pass --sample-issue",
            "permission": _permission("issue sub-issues", "read", "unknown", None, "no sample issue"),
            "count": None,
            "complete": False,
            "truncated": False,
        }
        features["dependencies"] = {
            "state": "unknown",
            "evidence": "not probed; pass --sample-issue",
            "permission": _permission("issue dependencies", "read", "unknown", None, "no sample issue"),
            "count": None,
            "complete": False,
            "truncated": False,
        }

    features["repository_board"] = {
        "state": "unknown",
        "evidence": "repository boards are UI-created and not API-discoverable",
        "permission": _permission("repository board", "read", "unknown", None, "UI-only"),
        "count": None,
        "complete": False,
        "truncated": False,
        "verified": False,
    }

    effective = config.effective if config.valid else None
    authority = {
        "lifecycle": effective.get("lifecycle_authority") if effective else None,
        "classification": (effective.get("classification") or {}).get("mode") if effective else None,
        "board_tier": (effective.get("board") or {}).get("tier") if effective else None,
    }
    if authority["lifecycle"] == "labels":
        lifecycle_available = features["labels"]["state"] == "supported"
    elif authority["lifecycle"] == "native_status":
        lifecycle_available = features["planning_statuses"]["state"] == "supported"
    else:
        lifecycle_available = False
    has_issues = repository.get("has_issues", True)
    task_list_available = bool(has_issues and (features["labels"]["state"] == "supported" or features["planning_statuses"]["state"] == "supported"))
    if authority["board_tier"] == "compatible":
        board_available: bool | str = False
    elif authority["board_tier"] == "projects":
        board_available = "unknown" if features["projects"]["state"] == "supported" else False
    elif authority["board_tier"] == "native":
        if features["repository_board"]["state"] == "supported":
            board_available = True
        elif features["repository_board"]["state"] == "unknown":
            board_available = "unknown"
        else:
            board_available = False
    else:
        board_available = "unknown"

    warnings: list[str] = []
    if auth is None:
        warnings.append("authentication evidence unavailable: %s" % (auth_error or {}).get("code", "unknown"))
    elif auth.method == "unknown":
        warnings.append("authentication method is unknown; permission evidence is not a grant")
    if authority["lifecycle"] is None:
        warnings.append("no project policy; raw facts mode; lifecycle authority is not configured")
    elif authority["lifecycle"] == "native_status" and not lifecycle_available:
        warnings.append("configured lifecycle authority native_status is unavailable; no automatic switch")
    elif authority["lifecycle"] == "labels" and not lifecycle_available:
        warnings.append("configured lifecycle authority labels is unavailable; no automatic switch")
    if authority["classification"] == "native_fields" and features["issue_fields"]["state"] != "supported":
        warnings.append("configured classification mode native_fields is unavailable; no automatic label fallback")
    if authority["classification"] == "native_fields" and features["issue_fields"].get("count") == 0:
        warnings.append("no issue fields are defined; the configured risk field may be absent")
    if features["projects"]["state"] == "unauthorized":
        warnings.append("optional Projects disabled; native lifecycle continues")
    if features["repository_board"]["state"] == "unknown" and authority["board_tier"] == "native":
        warnings.append("repository board not verified; do not claim a board")
    if authority["board_tier"] == "compatible":
        warnings.append("Compatible tier guarantees lifecycle and task-list, not a board layout")
    if features["sub_issues"]["state"] == "unknown":
        warnings.append("sub-issues not probed or unavailable; not treated as zero")
    if features["dependencies"]["state"] == "unknown":
        warnings.append("dependencies not probed or unavailable; not treated as empty")
    for feature_name, feature in features.items():
        if feature["state"] == "supported" and feature.get("complete") is False:
            warnings.append("%s result is incomplete/truncated; not treated as a complete fact" % feature_name)
    if not has_issues:
        warnings.append("repository issues are disabled")

    permission_counts: dict[str, int] = {}
    for feature in features.values():
        state = feature["permission"]["state"]
        permission_counts[state] = permission_counts.get(state, 0) + 1

    return {
        "transport": {"type": "gh", "mode": "read_only"},
        "policy_mode": config.policy_mode,
        "repository": repository,
        "authority": authority,
        "authority_mismatch": bool(
            authority["lifecycle"] is not None and not lifecycle_available
        ),
        "features": features,
        "auth": (auth.to_dict() if auth else {"method": "unknown", "actor": None, "scopes": [], "source": "unavailable"}),
        "auth_error": auth_error,
        "permission_counts": permission_counts,
        "board_levels": {
            "lifecycle_available": lifecycle_available,
            "task_list_available": task_list_available,
            "board_available": board_available,
            "board_verified": False,
        },
        "warnings": warnings,
    }
