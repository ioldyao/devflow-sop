"""Project configuration loading and validation.

The loader never writes user configuration. It keeps the raw document, the
validation result, and an effective read-only view separate (S5).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .errors import CONFIG_INVALID, CONFIG_MISSING, DevflowError

SCHEMA = "devflow.project/v1"
DEFAULT_CONFIG_PATH = Path(".devflow/config.json")
FULL_NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")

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
ALLOWED_RISK_KEYS = {"lightweight", "standard", "high"}

DEFAULT_RISK_OPTIONS = {
    "lightweight": "Lightweight",
    "standard": "Standard",
    "high": "High-risk",
}
DEFAULT_TASK_BRANCH_PATTERN = "devflow/<issue-number>-<slug>"
DEFAULT_DOCS_ROOT = "docs/devflow/tasks"


class DuplicateKeyError(ValueError):
    def __init__(self, key: str):
        super().__init__("duplicate JSON field: %s" % key)
        self.key = key


@dataclass
class ConfigResult:
    path: str
    raw: dict[str, Any] | None
    valid: bool
    errors: list[str]
    warnings: list[str]
    effective: dict[str, Any] | None
    policy_mode: str = "configured"

    def to_dict(self, include_raw: bool = False) -> dict[str, Any]:
        result: dict[str, Any] = {
            "path": self.path,
            "valid": self.valid,
            "policy_mode": self.policy_mode,
            "errors": self.errors,
            "warnings": self.warnings,
            "effective": self.effective,
        }
        if include_raw:
            result["raw"] = self.raw
        return result


def no_policy_config(path: str = "<none>") -> ConfigResult:
    """Explicit raw-facts mode for a target that has no matching project policy."""
    return ConfigResult(
        path=path,
        raw=None,
        valid=False,
        errors=[],
        warnings=["no project policy selected; raw facts only"],
        effective=None,
        policy_mode="raw",
    )


def config_path_for_root(repo_root: str | Path, explicit: str | None = None) -> Path:
    if explicit:
        return Path(explicit)
    return Path(repo_root) / DEFAULT_CONFIG_PATH


def _nonempty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _object(value: Any) -> dict[str, Any] | None:
    return value if isinstance(value, dict) else None


def _is_positive_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _unknown_keys(data: dict[str, Any], allowed: set[str], prefix: str, warnings: list[str]) -> None:
    for key in sorted(set(data) - allowed):
        warnings.append("unknown field: %s%s" % (prefix, key))


def validate_config(raw: Any, policy_mode: str = "configured") -> ConfigResult:
    errors: list[str] = []
    warnings: list[str] = []

    if not isinstance(raw, dict):
        return ConfigResult(
            path="",
            raw=None,
            valid=False,
            errors=["config root must be an object"],
            warnings=[],
            effective=None,
            policy_mode=policy_mode,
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
    if _nonempty_string(repository.get("full_name")) and not FULL_NAME_RE.match(repository["full_name"]):
        errors.append("invalid repository.full_name: expected owner/name")
    if "task_branch_pattern" in repository and not _nonempty_string(repository.get("task_branch_pattern")):
        errors.append("invalid repository.task_branch_pattern")

    docs = _object(raw.get("docs"))
    if raw.get("docs") is not None and docs is None:
        errors.append("invalid docs")
    if docs is not None:
        _unknown_keys(docs, ALLOWED_DOCS, "docs.", warnings)
        if "root" in docs and not _nonempty_string(docs.get("root")):
            errors.append("invalid docs.root")

    authority = raw.get("lifecycle_authority")
    authority_valid = isinstance(authority, str) and authority in {"native_status", "labels"}
    if not authority_valid:
        errors.append("invalid lifecycle_authority: %s" % authority)

    classification = _object(raw.get("classification"))
    if classification is None:
        errors.append("missing classification")
        classification = {}
    else:
        _unknown_keys(classification, ALLOWED_CLASSIFICATION, "classification.", warnings)
    mode = classification.get("mode")
    mode_valid = isinstance(mode, str) and mode in {"native_fields", "labels"}
    if not mode_valid:
        errors.append("invalid classification.mode: %s" % mode)
    if mode == "native_fields" and not _nonempty_string(classification.get("risk_field")):
        errors.append("missing classification.risk_field for native_fields")
    if mode == "labels" and classification.get("risk_field") not in (None, ""):
        warnings.append("classification.risk_field is ignored in labels mode")
    risk_options = classification.get("risk_options")
    if risk_options is not None:
        if not isinstance(risk_options, dict):
            errors.append("invalid classification.risk_options")
        else:
            _unknown_keys(risk_options, ALLOWED_RISK_KEYS, "classification.risk_options.", warnings)
            for key in ("lightweight", "standard", "high"):
                if key in risk_options and not _nonempty_string(risk_options.get(key)):
                    errors.append("invalid classification.risk_options.%s" % key)
            values = [
                str(value).strip().casefold()
                for value in risk_options.values()
                if _nonempty_string(value)
            ]
            if len(values) != len(set(values)):
                errors.append("classification.risk_options values must be unique")
            merged_values = [
                str(value).strip().casefold()
                for value in {**DEFAULT_RISK_OPTIONS, **risk_options}.values()
                if _nonempty_string(value)
            ]
            if len(merged_values) != len(set(merged_values)):
                errors.append("classification.risk_options merged values must be unique")

    board = _object(raw.get("board"))
    if board is None:
        errors.append("missing board")
        board = {}
    else:
        _unknown_keys(board, ALLOWED_BOARD, "board.", warnings)
    tier = board.get("tier")
    tier_valid = isinstance(tier, str) and tier in {"native", "projects", "compatible"}
    if not tier_valid:
        errors.append("invalid board.tier: %s" % tier)
    if "project_owner" in board and board.get("project_owner") is not None and not _nonempty_string(board.get("project_owner")):
        errors.append("invalid board.project_owner")
    if "project_number" in board and board.get("project_number") is not None and not _is_positive_int(board.get("project_number")):
        errors.append("invalid board.project_number")
    has_owner = _nonempty_string(board.get("project_owner"))
    has_number = _is_positive_int(board.get("project_number"))
    if tier == "projects":
        if has_owner != has_number:
            errors.append("projects tier requires both project_owner and project_number, or neither")
        elif not has_owner:
            warnings.append("projects board tier has no project_owner/project_number")
    elif has_owner or has_number:
        warnings.append("project_owner/project_number are ignored outside projects tier")

    if authority_valid and tier_valid:
        if authority == "labels" and tier in {"native", "projects"}:
            errors.append("board.tier %s requires lifecycle_authority native_status" % tier)
        if authority == "native_status" and tier == "compatible":
            errors.append("board.tier compatible requires lifecycle_authority labels")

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
            "policy_mode": policy_mode,
            "repository": {
                "id": repository["id"],
                "full_name": repository["full_name"],
                "integration_branch": repository["integration_branch"],
                "task_branch_pattern": repository.get("task_branch_pattern") or DEFAULT_TASK_BRANCH_PATTERN,
            },
            "docs": {"root": (docs or {}).get("root") or DEFAULT_DOCS_ROOT},
            "lifecycle_authority": authority,
            "classification": {
                "mode": mode,
                "risk_field": classification.get("risk_field"),
                "risk_options": {**DEFAULT_RISK_OPTIONS, **(risk_options or {})},
            },
            "board": {
                "tier": tier,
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
        policy_mode=policy_mode,
    )


def _object_pairs_no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateKeyError(key)
        result[key] = value
    return result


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
            raw = json.load(handle, object_pairs_hook=_object_pairs_no_duplicates)
    except DuplicateKeyError as exc:
        return ConfigResult(
            path=str(config_path),
            raw=None,
            valid=False,
            errors=[str(exc)],
            warnings=[],
            effective=None,
        )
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
