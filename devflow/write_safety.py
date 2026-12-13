"""Write authorization and capability evidence.

Two independent gates are required before a mutation:

1. user/task authorization (an explicit request, represented by a CLI flag);
2. GitHub platform permission evidence read from the target repository.

A failed capability read never silently changes lifecycle or classification
authority. The caller reports the gap and stops.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .config import ConfigResult
from .errors import (
    AUTHORITY_UNAVAILABLE,
    CAPABILITY_MISSING,
    IDENTITY_MISMATCH,
    PERMISSION_DENIED,
    PERMISSION_UNKNOWN,
    POLICY_REFUSED,
    UNSUPPORTED,
    DevflowError,
)
from .identity import IdentityResult
from .transport import Paginated, Transport

WRITE_PERMISSIONS = {"issue_write", "labels", "fields", "type", "status", "relationship"}


@dataclass
class AuthorizationEvidence:
    user_authorized: bool
    policy_mode: str
    policy_match: bool
    credential_method: str
    actor: str | None
    credential_scopes: list[str]
    credential_scope_state: str
    repository_permissions: dict[str, Any] | None
    required_permission: str
    target_permission_state: str
    target_permission_source: str
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "user_authorized": self.user_authorized,
            "policy_mode": self.policy_mode,
            "policy_match": self.policy_match,
            "credential_method": self.credential_method,
            "actor": self.actor,
            "credential_scopes": self.credential_scopes,
            "credential_scope_state": self.credential_scope_state,
            "repository_permissions": self.repository_permissions,
            "required_permission": self.required_permission,
            "target_permission_state": self.target_permission_state,
            "target_permission_source": self.target_permission_source,
            "warnings": self.warnings,
        }


def _credential_scope_state(method: str, scopes: list[str]) -> str:
    if method in {"classic_pat", "oauth"}:
        return "scopes_present" if scopes else "scopes_absent"
    if method == "fine_grained_pat":
        return "fine_grained_not_exposed"
    if method in {"github_app", "user_to_server", "actions_token"}:
        return "method_grants_not_exposed"
    return "unknown_method"


def _permission_state(
    method: str,
    scopes: list[str],
    permissions: Any,
    required: str,
) -> tuple[str, str]:
    if required not in WRITE_PERMISSIONS:
        raise ValueError("unknown write permission: %s" % required)
    if isinstance(permissions, dict):
        if any(permissions.get(key) is True for key in ("admin", "maintain", "push")):
            return "allowed", "repository.permissions push-or-higher"
        if required == "status" and permissions.get("triage") is True:
            return "allowed", "repository.permissions triage"
        if any(key in permissions for key in ("pull", "triage", "push", "maintain", "admin")):
            return "denied", "repository.permissions insufficient"
        return "unknown", "repository.permissions has an unrecognized shape"
    # Credential scopes are not resource-scoped proof of write access. Classic
    # repo/public_repo and token grant strings cannot confirm the target.
    if method in {"classic_pat", "oauth"}:
        if scopes:
            return "unknown", "classic scopes do not prove target write permission"
        return "unknown", "classic credential exposes no scopes"
    if method == "fine_grained_pat":
        return "unknown", "fine-grained token grants are not exposed by gh auth status"
    if method in {"github_app", "user_to_server", "actions_token"}:
        return "unknown", "%s permissions are not exposed by gh auth status" % method
    return "unknown", "credential method is unknown"


def preflight_write(
    transport: Transport,
    identity: IdentityResult,
    config: ConfigResult,
    authorized: bool,
    required_permission: str,
) -> AuthorizationEvidence:
    if not authorized:
        raise DevflowError(
            POLICY_REFUSED,
            "explicit user authorization is required for writes",
            {"reason": "missing_user_authorization"},
        )
    if config.policy_mode != "configured" or not config.valid or not config.effective:
        raise DevflowError(
            POLICY_REFUSED,
            "writes require a valid project policy; raw-facts mode is read-only",
            {"reason": "policy_not_configured", "policy_mode": config.policy_mode},
        )
    if not identity.policy_match:
        raise DevflowError(
            IDENTITY_MISMATCH,
            "target repository does not match the configured project policy",
            identity.policy_mismatch or {},
        )
    if identity.repository.get("has_issues") is False:
        raise DevflowError(
            POLICY_REFUSED,
            "issues are disabled for the target repository",
            {"repository": identity.repository.get("full_name")},
        )
    auth = transport.auth_evidence()
    permissions = identity.repository.get("permissions")
    if not isinstance(permissions, dict):
        # A repository-scoped read can expose the authenticated user's permission
        # map without probing a write. Identity resolution by node ID cannot.
        try:
            repository = transport.rest_get("/repos/%s" % identity.repository["full_name"])
        except DevflowError:
            repository = None
        if isinstance(repository, dict) and isinstance(repository.get("permissions"), dict):
            permissions = repository["permissions"]
    state, source = _permission_state(
        auth.method,
        list(auth.scopes),
        permissions,
        required_permission,
    )
    evidence = AuthorizationEvidence(
        user_authorized=True,
        policy_mode=config.policy_mode,
        policy_match=identity.policy_match,
        credential_method=auth.method,
        actor=auth.actor,
        credential_scopes=list(auth.scopes),
        credential_scope_state=_credential_scope_state(auth.method, list(auth.scopes)),
        repository_permissions=permissions if isinstance(permissions, dict) else None,
        required_permission=required_permission,
        target_permission_state=state,
        target_permission_source=source,
    )
    if state == "denied":
        raise DevflowError(
            PERMISSION_DENIED,
            "GitHub permission evidence does not allow this write",
            evidence.to_dict(),
        )
    if state == "unknown":
        raise DevflowError(
            PERMISSION_UNKNOWN,
            "GitHub permission evidence is insufficient to authorize this write",
            evidence.to_dict(),
        )
    return evidence


def planning_statuses(transport: Transport, full_name: str) -> list[str]:
    try:
        data = transport.rest_get("/repos/%s/planning-statuses" % full_name)
    except DevflowError as exc:
        raise DevflowError(
            AUTHORITY_UNAVAILABLE,
            "native issue statuses are unavailable; lifecycle writes are stopped",
            {"cause": exc.to_dict()},
        ) from exc
    if not isinstance(data, list):
        raise DevflowError(
            AUTHORITY_UNAVAILABLE,
            "native issue status catalog has an unexpected shape",
            {"cause": "PARSE_ERROR"},
        )
    names = [item.get("name") for item in data if isinstance(item, dict) and isinstance(item.get("name"), str)]
    if not names:
        raise DevflowError(AUTHORITY_UNAVAILABLE, "native issue status catalog is empty", {})
    return names


def issue_types(transport: Transport, full_name: str) -> list[str]:
    try:
        data = transport.rest_get("/repos/%s/issue-types" % full_name)
    except DevflowError as exc:
        raise DevflowError(
            UNSUPPORTED,
            "native issue types are unavailable",
            {"cause": exc.to_dict()},
        ) from exc
    if not isinstance(data, list):
        raise DevflowError(UNSUPPORTED, "issue type catalog has an unexpected shape", {})
    return [
        item["name"]
        for item in data
        if isinstance(item, dict) and isinstance(item.get("name"), str) and item.get("is_enabled", True)
    ]


def repository_labels(transport: Transport, full_name: str) -> Paginated:
    try:
        return transport.rest_list("/repos/%s/labels" % full_name)
    except DevflowError as exc:
        raise DevflowError(
            CAPABILITY_MISSING,
            "repository labels are unavailable",
            {"cause": exc.to_dict()},
        ) from exc


def labels_by_name(transport: Transport, full_name: str) -> dict[str, dict[str, Any]]:
    paginated = repository_labels(transport, full_name)
    if not paginated.complete:
        raise DevflowError(
            CAPABILITY_MISSING,
            "repository label list is incomplete; label existence cannot be confirmed",
            {"pages": paginated.pages, "truncated": paginated.truncated},
        )
    result: dict[str, dict[str, Any]] = {}
    for item in paginated.items:
        if isinstance(item, dict) and isinstance(item.get("name"), str):
            result[item["name"].casefold()] = item
    return result


def require_labels_exist(transport: Transport, full_name: str, names: list[str]) -> None:
    if not names:
        return
    existing = labels_by_name(transport, full_name)
    missing = sorted({name for name in names if name.casefold() not in existing})
    if missing:
        raise DevflowError(
            CAPABILITY_MISSING,
            "labels must exist before they are applied; preview and explicitly create missing labels",
            {"missing": missing},
        )


def field_definitions(transport: Transport, owner: str, name: str) -> list[dict[str, Any]]:
    try:
        data = transport.issue_fields(owner, name)
    except DevflowError as exc:
        raise DevflowError(
            CAPABILITY_MISSING,
            "native issue fields are unavailable",
            {"cause": exc.to_dict()},
        ) from exc
    repository = data.get("repository") if isinstance(data, dict) else None
    connection = (repository or {}).get("issueFields") if isinstance(repository, dict) else None
    if not isinstance(connection, dict):
        raise DevflowError(CAPABILITY_MISSING, "native issue field response is malformed", {})
    if (connection.get("pageInfo") or {}).get("hasNextPage"):
        raise DevflowError(CAPABILITY_MISSING, "native issue field list is incomplete", {})
    nodes = connection.get("nodes")
    if nodes is None:
        if connection.get("totalCount") in (0, None):
            return []
        raise DevflowError(
            CAPABILITY_MISSING,
            "native issue field definitions were not returned",
            {"total_count": connection.get("totalCount")},
        )
    if not isinstance(nodes, list):
        raise DevflowError(CAPABILITY_MISSING, "native issue field nodes are malformed", {})
    return [node for node in nodes if isinstance(node, dict) and node.get("name")]


def risk_field_definition(
    transport: Transport,
    owner: str,
    name: str,
    risk_field: str,
    risk_options: dict[str, str],
) -> dict[str, Any]:
    fields = field_definitions(transport, owner, name)
    matches = [item for item in fields if item.get("name") == risk_field]
    if len(matches) != 1:
        raise DevflowError(
            CAPABILITY_MISSING,
            "configured native risk field is missing or ambiguous",
            {"risk_field": risk_field, "matches": len(matches)},
        )
    item = matches[0]
    if item.get("dataType") != "single_select":
        raise DevflowError(
            CAPABILITY_MISSING,
            "configured native risk field is not single-select",
            {"risk_field": risk_field, "data_type": item.get("dataType")},
        )
    raw_id = item.get("fullDatabaseId", item.get("databaseId"))
    try:
        field_id = int(raw_id)
    except (TypeError, ValueError):
        raise DevflowError(
            CAPABILITY_MISSING,
            "configured native risk field has no numeric database id",
            {"risk_field": risk_field},
        )
    options = [option.get("name") for option in item.get("options") or [] if isinstance(option, dict)]
    missing = sorted({option for option in risk_options.values() if option not in options})
    if missing:
        raise DevflowError(
            CAPABILITY_MISSING,
            "configured risk options are missing from the native field",
            {"risk_field": risk_field, "missing": missing, "options": options},
        )
    return {"id": field_id, "name": risk_field, "options": options}


