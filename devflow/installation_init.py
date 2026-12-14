"""Explicit project policy initialization; never overwrites a config."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from .config import DEFAULT_RISK_OPTIONS, SCHEMA, load_config, validate_config
from .errors import CONFIG_EXISTS, CONFIG_INVALID, IDENTITY_MISMATCH, DevflowError
from .identity import resolve_identity
from .installation_contract import validate_config_rel_path
from .installation_fs import publish_no_clobber, safe_config_join
from .transport import GhTransport

TEMPLATE_SCHEMA = "devflow.project-template/v1"


def template_config() -> dict[str, Any]:
    return {
        "schema": TEMPLATE_SCHEMA,
        "status": "incomplete_template",
        "missing": [
            "repository.id",
            "repository.full_name",
            "repository.integration_branch",
            "lifecycle_authority",
            "classification.mode",
        ],
        "repository": {
            "id": "<fill from verified repository identity>",
            "full_name": "<owner/name>",
            "integration_branch": "<verified default/integration branch>",
        },
        "lifecycle_authority": "<native_status|labels>",
        "classification": {
            "mode": "<native_fields|labels>",
            "risk_field": "<required only for native_fields>",
            "risk_options": DEFAULT_RISK_OPTIONS,
        },
        "board": {"tier": "native", "project_owner": None, "project_number": None},
    }


def _atomic_exclusive_write(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".devflow-init-", dir=str(path.parent))
    temp = Path(name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            publish_no_clobber(temp, path)
        except DevflowError as exc:
            raise DevflowError(CONFIG_EXISTS, "configuration path already exists", {"path": str(path)}) from exc
    finally:
        try:
            temp.unlink()
        except FileNotFoundError:
            pass


def _write_json(path: Path, data: dict[str, Any]) -> None:
    _atomic_exclusive_write(path, (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


def init_template(project_root: str | Path, config_path: str = ".devflow/config.template.json", *, apply: bool = False) -> dict[str, Any]:
    root = Path(project_root).resolve(strict=True)
    relative = validate_config_rel_path(config_path)
    target = safe_config_join(root, relative)
    if target.exists():
        raise DevflowError(CONFIG_EXISTS, "configuration path already exists; it will not be overwritten", {"path": relative})
    report = {
        "operation": "init",
        "mode": "template",
        "path": relative,
        "outcome": "planned" if not apply else "confirmed_success",
        "initialized": False,
        "template_created": bool(apply),
        "missing": template_config()["missing"],
        "writes_performed": bool(apply),
    }
    if apply:
        _write_json(target, template_config())
    return report


def configured_config(
    project_root: str | Path,
    *,
    repository: str,
    integration_branch: str | None,
    lifecycle_authority: str,
    classification_mode: str,
    risk_field: str | None = None,
    docs_root: str = "docs/devflow/tasks",
) -> dict[str, Any]:
    root = Path(project_root).resolve(strict=True)
    if lifecycle_authority not in {"native_status", "labels"}:
        raise DevflowError(CONFIG_INVALID, "unsupported lifecycle authority", {})
    if classification_mode not in {"native_fields", "labels"}:
        raise DevflowError(CONFIG_INVALID, "unsupported classification mode", {})
    config_path = root / ".devflow" / "config.json"
    # Resolve the requested target through the existing identity logic. The
    # caller checks the requested target path; this policy lookup never writes.
    from .config import no_policy_config

    raw_facts = no_policy_config(str(config_path))
    transport = GhTransport()
    identity = resolve_identity(transport, raw_facts, repo_root=root, explicit_repo=repository)
    observed_name = identity.repository.get("full_name")
    observed_id = identity.repository.get("id")
    if not isinstance(observed_name, str) or not isinstance(observed_id, str):
        raise DevflowError(IDENTITY_MISMATCH, "read-only repository identity lacks required facts", {})
    branch = integration_branch or identity.repository.get("default_branch")
    if not isinstance(branch, str) or not branch:
        raise DevflowError(CONFIG_INVALID, "integration branch was not supplied or observed", {})
    raw: dict[str, Any] = {
        "schema": SCHEMA,
        "repository": {
            "id": observed_id,
            "full_name": observed_name,
            "integration_branch": branch,
        },
        "docs": {"root": docs_root},
        "lifecycle_authority": lifecycle_authority,
        "classification": {
            "mode": classification_mode,
            "risk_field": risk_field if classification_mode == "native_fields" else None,
            "risk_options": DEFAULT_RISK_OPTIONS,
        },
        "board": {"tier": "native" if lifecycle_authority == "native_status" else "compatible", "project_owner": None, "project_number": None},
        "providers": {"design": "native", "implement": "native", "review": "native"},
    }
    validation = validate_config(raw)
    if not validation.valid:
        raise DevflowError(CONFIG_INVALID, "generated project configuration is invalid", {"errors": validation.errors})
    return raw


def init_configured(
    project_root: str | Path,
    *,
    repository: str,
    integration_branch: str | None,
    lifecycle_authority: str,
    classification_mode: str,
    risk_field: str | None = None,
    config_path: str = ".devflow/config.json",
    apply: bool = False,
) -> dict[str, Any]:
    root = Path(project_root).resolve(strict=True)
    relative = validate_config_rel_path(config_path)
    target = safe_config_join(root, relative)
    if target.exists():
        raise DevflowError(CONFIG_EXISTS, "configuration path already exists; it will not be overwritten", {"path": relative})
    raw = configured_config(
        root,
        repository=repository,
        integration_branch=integration_branch,
        lifecycle_authority=lifecycle_authority,
        classification_mode=classification_mode,
        risk_field=risk_field,
    )
    report = {
        "operation": "init",
        "mode": "configured",
        "path": relative,
        "outcome": "planned" if not apply else "confirmed_success",
        "initialized": bool(apply),
        "repository": raw["repository"],
        "authority": {"lifecycle": lifecycle_authority, "classification": classification_mode},
        "writes_performed": bool(apply),
    }
    if apply:
        _write_json(target, raw)
        validated = load_config(target)
        if not validated.valid:
            raise DevflowError(CONFIG_INVALID, "written config failed existing validator", {"errors": validated.errors})
    return report
