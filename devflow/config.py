"""Project configuration loading and validation.

The loader never writes user configuration. It keeps the raw document, the
validation result, and an effective read-only view separate (S5).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .errors import CONFIG_INVALID, CONFIG_MISSING, DevflowError

SCHEMA = "devflow.project/v1"
DEFAULT_CONFIG_PATH = Path(".devflow/config.json")

ALLOWED_TOP_LEVEL = {
    "schema",
    "repository",
    "docs",
    "lifecycle_authority",
    "classification",
    "board",
    "providers",
}
ALLOWED_REPOSITORY = {"id", "full_name", "integration_branch", "task_branch_pattern"}
ALLOWED_DOCS = {"root"}
ALLOWED_CLASSIFICATION = {"mode", "risk_field", "risk_options"}
ALLOWED_BOARD = {"tier", "project_owner", "project_number"}
ALLOWED_PROVIDERS = {"design", "implement", "review"}

DEFAULT_RISK_OPTIONS = {
    "lightweight": "Lightweight",
    "standard": "Standard",
    "high": "High-risk",
}
DEFAULT_TASK_BRANCH_PATTERN = "devflow/<issue-number>-<slug>"
DEFAULT_DOCS_ROOT = "docs/devflow/tasks"


@dataclass
class ConfigResult:
    path: str
    raw: dict[str, Any] | None
    valid: bool
    errors: list[str]
    warnings: list[str]
    effective: dict[str, Any] | None

    def to_dict(self, include_raw: bool = False) -> dict[str, Any]:
        result: dict[str, Any] = {
            "path": self.path,
            "valid": self.valid,
            "errors": self.errors,
            "warnings": self.warnings,
            "effective": self.effective,
        }
        if include_raw:
            result["raw"] = self.raw
        return result


def _nonempty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _object(value: Any) -> dict[str, Any] | None:
    return value if isinstance(value, dict) else None


def _unknown_keys(data: dict[str, Any], allowed: set[str], prefix: str, warnings: list[str]) -> None:
    for key in sorted(set(data) - allowed):
        warnings.append("unknown field: %s%s" % (prefix, key))


def validate_config(raw: Any) -> ConfigResult:
    errors: list[str] = []
    warnings: list[str] = []

    if not isinstance(raw, dict):
        return ConfigResult(
            path="",
            raw=raw if isinstance(raw, dict) else None,
            valid=False,
            errors=["config root must be an object"],
            warnings=[],
            effective=None,
        )

    _unknown_keys(raw, ALLOWED_TOP_LEVEL, "", warnings)

    if "schema" not in raw:
        errors.append("missing schema")
    elif raw.get("schema") != SCHEMA:
        errors.append("invalid schema: %s" % raw.get("schema"))

    repository = _object(raw.get("repository"))
    if repository is None:
        errors.append("missing repository")
        repository = {}
    else:
        _unknown_keys(repository, ALLOWED_REPOSITORY, "repository.", warnings)
    for field in ("id", "full_name", "integration_branch"):
        if not _nonempty_string(repository.get(field)):
            errors.append("missing repository.%s" % field)
    if "task_branch_pattern" in repository and not _nonempty_string(repository.get("task_branch_pattern")):
        errors.append("invalid repository.task_branch_pattern")

    docs = _object(raw.get("docs"))
    if raw.get("docs") is not None and docs is None:
        errors.append("invalid docs")
    if docs is not None:
        _unknown_keys(docs, ALLOWED_DOCS, "docs.", warnings)
        if "root" in docs and not _nonempty_string(docs.get("root")):
            errors.append("invalid docs.root")

    if raw.get("lifecycle_authority") not in {"native_status", "labels"}:
        errors.append("invalid lifecycle_authority: %s" % raw.get("lifecycle_authority"))

    classification = _object(raw.get("classification"))
    if classification is None:
        errors.append("missing classification")
        classification = {}
    else:
        _unknown_keys(classification, ALLOWED_CLASSIFICATION, "classification.", warnings)
    if classification.get("mode") not in {"native_fields", "labels"}:
        errors.append("invalid classification.mode: %s" % classification.get("mode"))
    if classification.get("mode") == "native_fields" and not _nonempty_string(classification.get("risk_field")):
        errors.append("missing classification.risk_field for native_fields")
    if classification.get("mode") == "labels" and classification.get("risk_field") not in (None, ""):
        warnings.append("classification.risk_field is ignored in labels mode")
    risk_options = classification.get("risk_options")
    if risk_options is not None:
        if not isinstance(risk_options, dict):
            errors.append("invalid classification.risk_options")
        else:
            for key in ("lightweight", "standard", "high"):
                if key in risk_options and not _nonempty_string(risk_options.get(key)):
                    errors.append("invalid classification.risk_options.%s" % key)

    board = _object(raw.get("board"))
    if board is None:
        errors.append("missing board")
        board = {}
    else:
        _unknown_keys(board, ALLOWED_BOARD, "board.", warnings)
    if board.get("tier") not in {"native", "projects", "compatible"}:
        errors.append("invalid board.tier: %s" % board.get("tier"))
    if board.get("tier") == "projects":
        if board.get("project_owner") is None and board.get("project_number") is None:
            warnings.append("projects board tier has no project_owner/project_number")

    providers = _object(raw.get("providers"))
    if raw.get("providers") is not None and providers is None:
        errors.append("invalid providers")
    if providers is not None:
        _unknown_keys(providers, ALLOWED_PROVIDERS, "providers.", warnings)
        for key, value in providers.items():
            if not _nonempty_string(value):
                errors.append("invalid providers.%s" % key)

    valid = not errors
    effective = None
    if valid:
        effective = {
            "schema": SCHEMA,
            "repository": {
                "id": repository["id"],
                "full_name": repository["full_name"],
                "integration_branch": repository["integration_branch"],
                "task_branch_pattern": repository.get("task_branch_pattern") or DEFAULT_TASK_BRANCH_PATTERN,
            },
            "docs": {"root": (docs or {}).get("root") or DEFAULT_DOCS_ROOT},
            "lifecycle_authority": raw["lifecycle_authority"],
            "classification": {
                "mode": classification["mode"],
                "risk_field": classification.get("risk_field"),
                "risk_options": risk_options or dict(DEFAULT_RISK_OPTIONS),
            },
            "board": {
                "tier": board["tier"],
                "project_owner": board.get("project_owner"),
                "project_number": board.get("project_number"),
            },
            "providers": providers or {},
        }

    return ConfigResult(
        path="",
        raw=raw,
        valid=valid,
        errors=errors,
        warnings=warnings,
        effective=effective,
    )


def load_config(path: str | Path = DEFAULT_CONFIG_PATH) -> ConfigResult:
    config_path = Path(path)
    if not config_path.exists():
        return ConfigResult(
            path=str(config_path),
            raw=None,
            valid=False,
            errors=["config not found: %s" % config_path],
            warnings=[],
            effective=None,
        )
    try:
        with config_path.open(encoding="utf-8") as handle:
            raw = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        return ConfigResult(
            path=str(config_path),
            raw=None,
            valid=False,
            errors=["cannot read config: %s" % exc],
            warnings=[],
            effective=None,
        )
    result = validate_config(raw)
    result.path = str(config_path)
    return result


def require_valid_config(path: str | Path = DEFAULT_CONFIG_PATH) -> ConfigResult:
    result = load_config(path)
    if not result.valid:
        raise DevflowError(
            CONFIG_INVALID,
            "configuration is invalid",
            {"path": result.path, "errors": result.errors, "warnings": result.warnings},
        )
    return result


def missing_config_error(path: str | Path) -> DevflowError:
    return DevflowError(CONFIG_MISSING, "configuration is missing", {"path": str(path)})
