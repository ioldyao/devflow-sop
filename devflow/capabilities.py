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

ISSUE_FIELDS_QUERY = """
query($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) {
    issueFields(first: 100) { totalCount }
  }
}
""".strip()

PROJECTS_QUERY = """
query($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) {
    projectsV2(first: 1) { totalCount }
  }
}
""".strip()


def _permission(resource: str, operation: str, state: str, status: int | None = None, evidence: str = "") -> dict[str, Any]:
    return {
        "resource": resource,
        "operation": operation,
        "state": state,
        "http_status": status,
        "evidence": evidence,
    }


def _map_error(exc: DevflowError) -> tuple[str, str, int | None]:
    status = exc.detail.get("status") if isinstance(exc.detail, dict) else None
    if exc.code in {AUTH_MISSING, PERMISSION_DENIED}:
        return "unauthorized", "denied", status
    if exc.code in {RATE_LIMITED, TEMPORARILY_UNAVAILABLE, OFFLINE}:
        return "temporarily_unavailable", "unknown", status
    if exc.code == NOT_FOUND:
        return "unsupported", "unknown", status
    if exc.code == PARSE_ERROR:
        return "unknown", "unknown", status
    return "unknown", "unknown", status


def _capability(
    transport: Transport,
    resource: str,
    operation: str,
    probe: Callable[[], tuple[int | None, str]],
) -> dict[str, Any]:
    try:
        count, evidence = probe()
        return {
            "state": "supported",
            "evidence": evidence,
            "permission": _permission(resource, operation, "granted", 200, evidence),
            "count": count,
        }
    except DevflowError as exc:
        state, permission_state, status = _map_error(exc)
        return {
            "state": state,
            "evidence": "%s: %s" % (exc.code, exc.message),
            "permission": _permission(resource, operation, permission_state, status, exc.code),
            "count": None,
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

    try:
        auth: AuthEvidence | None = transport.auth_evidence()
        auth_error = None
    except DevflowError as exc:
        auth = None
        auth_error = exc.to_dict()

    def planning_statuses() -> tuple[int | None, str]:
        data = transport.rest_get("/repos/%s/planning-statuses" % full_name)
        if not isinstance(data, list):
            raise DevflowError(PARSE_ERROR, "planning-statuses did not return a list", {})
        return len(data), "HTTP 200; %d statuses" % len(data)

    def issue_types() -> tuple[int | None, str]:
        data = transport.rest_get("/repos/%s/issue-types" % full_name)
        if not isinstance(data, list):
            raise DevflowError(PARSE_ERROR, "issue-types did not return a list", {})
        return len(data), "HTTP 200; %d types" % len(data)

    def issue_fields() -> tuple[int | None, str]:
        data = transport.graphql(ISSUE_FIELDS_QUERY, {"owner": identity.repository["full_name"].split("/")[0], "name": identity.repository["full_name"].split("/")[1]})
        fields = (data.get("repository") or {}).get("issueFields") or {}
        total = fields.get("totalCount")
        if not isinstance(total, int):
            raise DevflowError(PARSE_ERROR, "issueFields totalCount missing", {})
        return total, "GraphQL HTTP 200; %d fields" % total

    def labels() -> tuple[int | None, str]:
        data = transport.rest_get("/repos/%s/labels" % full_name, {"per_page": 1})
        if not isinstance(data, list):
            raise DevflowError(PARSE_ERROR, "labels did not return a list", {})
        return None, "HTTP 200"

    def sub_issues() -> tuple[int | None, str]:
        if sample_issue is None:
            raise DevflowError(PARSE_ERROR, "no sample issue for sub-issue probe", {"probe": "not_run"})
        data = transport.rest_get("/repos/%s/issues/%d/sub_issues" % (full_name, sample_issue))
        if not isinstance(data, list):
            raise DevflowError(PARSE_ERROR, "sub_issues did not return a list", {})
        return len(data), "HTTP 200; %d sub-issues" % len(data)

    def dependencies() -> tuple[int | None, str]:
        if sample_issue is None:
            raise DevflowError(PARSE_ERROR, "no sample issue for dependency probe", {"probe": "not_run"})
        blocked_by = transport.rest_get("/repos/%s/issues/%d/dependencies/blocked_by" % (full_name, sample_issue))
        blocking = transport.rest_get("/repos/%s/issues/%d/dependencies/blocking" % (full_name, sample_issue))
        if not isinstance(blocked_by, list) or not isinstance(blocking, list):
            raise DevflowError(PARSE_ERROR, "dependency endpoints did not return lists", {})
        return len(blocked_by) + len(blocking), "HTTP 200; %d blocked_by, %d blocking" % (len(blocked_by), len(blocking))

    def projects() -> tuple[int | None, str]:
        owner, name = identity.repository["full_name"].split("/", 1)
        data = transport.graphql(PROJECTS_QUERY, {"owner": owner, "name": name})
        project_data = (data.get("repository") or {}).get("projectsV2") or {}
        total = project_data.get("totalCount")
        if not isinstance(total, int):
            raise DevflowError(PARSE_ERROR, "projectsV2 totalCount missing", {})
        return total, "GraphQL HTTP 200; %d projects" % total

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
    for name, (resource, operation, probe) in feature_probes.items():
        features[name] = _capability(transport, resource, operation, probe)

    if sample_issue is None:
        features["sub_issues"] = {
            "state": "unknown",
            "evidence": "not probed; pass --sample-issue",
            "permission": _permission("issue sub-issues", "read", "unknown", None, "no sample issue"),
            "count": None,
        }
        features["dependencies"] = {
            "state": "unknown",
            "evidence": "not probed; pass --sample-issue",
            "permission": _permission("issue dependencies", "read", "unknown", None, "no sample issue"),
            "count": None,
        }

    features["repository_board"] = {
        "state": "unknown",
        "evidence": "repository boards are UI-created and not API-discoverable",
        "permission": _permission("repository board", "read", "unknown", None, "UI-only"),
        "count": None,
        "verified": False,
    }

    authority = {
        "lifecycle": (config.effective or {}).get("lifecycle_authority"),
        "classification": ((config.effective or {}).get("classification") or {}).get("mode"),
        "board_tier": ((config.effective or {}).get("board") or {}).get("tier"),
    }
    if authority["lifecycle"] == "labels":
        lifecycle_available = features["labels"]["state"] == "supported"
    else:
        lifecycle_available = features["planning_statuses"]["state"] == "supported"
    has_issues = repository.get("has_issues", True)
    task_list_available = bool(has_issues and (features["labels"]["state"] == "supported" or features["planning_statuses"]["state"] == "supported"))
    if authority["board_tier"] == "compatible":
        board_available: bool | str = False
    elif authority["board_tier"] == "projects":
        board_available = "unknown" if features["projects"]["state"] == "supported" else False
    elif features["repository_board"]["state"] == "supported":
        board_available = True
    elif features["repository_board"]["state"] == "unknown":
        board_available = "unknown"
    else:
        board_available = False

    warnings: list[str] = []
    if auth is None:
        warnings.append("authentication evidence unavailable: %s" % (auth_error or {}).get("code", "unknown"))
    elif auth.method == "unknown":
        warnings.append("authentication method is unknown; permission evidence is not a grant")
    if authority["lifecycle"] == "native_status" and not lifecycle_available:
        warnings.append("configured lifecycle authority native_status is unavailable; no automatic switch")
    if authority["lifecycle"] == "labels" and not lifecycle_available:
        warnings.append("configured lifecycle authority labels is unavailable; no automatic switch")
    if authority["classification"] == "native_fields" and features["issue_fields"]["state"] != "supported":
        warnings.append("configured classification mode native_fields is unavailable; no automatic label fallback")
    if authority["classification"] == "native_fields" and features["issue_fields"].get("count") == 0:
        warnings.append("no issue fields are defined; the configured risk field may be absent")
    if features["projects"]["state"] == "unauthorized":
        warnings.append("optional Projects disabled; native lifecycle continues")
    if features["repository_board"]["state"] == "unknown":
        warnings.append("repository board not verified; do not claim a board")
    if authority["board_tier"] == "compatible":
        warnings.append("Compatible tier guarantees lifecycle and task-list, not a board layout")
    if features["sub_issues"]["state"] == "unknown":
        warnings.append("sub-issues not probed or unavailable; not treated as zero")
    if features["dependencies"]["state"] == "unknown":
        warnings.append("dependencies not probed or unavailable; not treated as empty")
    if not has_issues:
        warnings.append("repository issues are disabled")

    permission_counts: dict[str, int] = {}
    for feature in features.values():
        state = feature["permission"]["state"]
        permission_counts[state] = permission_counts.get(state, 0) + 1

    return {
        "transport": {"type": "gh", "mode": "read_only"},
        "repository": repository,
        "authority": authority,
        "authority_mismatch": bool(
            (authority["lifecycle"] == "native_status" and not lifecycle_available)
            or (authority["lifecycle"] == "labels" and not lifecycle_available)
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
