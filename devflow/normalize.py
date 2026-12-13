"""Normalization of native GitHub issue facts.

S1: risk reads only the configured classification authority.
S2: unavailable dependencies/sub-issues are unknown, not empty/zero.
"""

from __future__ import annotations

from typing import Any

from .config import ConfigResult
from .errors import DevflowError

LIFECYCLE_LABELS = {
    "devflow:status/backlog": ("Backlog", "backlog"),
    "devflow:status/todo": ("Todo", "planned"),
    "devflow:status/in-progress": ("In progress", "started"),
    "devflow:status/in-review": ("In review", "started"),
    "devflow:status/done": ("Done", "completed"),
    "devflow:status/not-planned": ("Not planned", "not_planned"),
    "devflow:status/duplicate": ("Duplicate", "duplicate"),
}

RISK_LABELS = {
    "devflow:risk/lightweight": "Lightweight",
    "devflow:risk/standard": "Standard",
    "devflow:risk/high": "High-risk",
}


def label_names(labels: Any) -> list[str]:
    if not isinstance(labels, list):
        return []
    names: list[str] = []
    for label in labels:
        if isinstance(label, str):
            names.append(label)
        elif isinstance(label, dict) and isinstance(label.get("name"), str):
            names.append(label["name"])
    return names


def _issue_summary(issue: Any) -> dict[str, Any]:
    if not isinstance(issue, dict):
        return {"number": None, "title": None, "state": None, "url": None}
    return {
        "number": issue.get("number"),
        "title": issue.get("title"),
        "state": issue.get("state"),
        "url": issue.get("html_url"),
    }


def _status_category(status: dict[str, Any]) -> str | None:
    category = status.get("category")
    if isinstance(category, str):
        return category
    if isinstance(category, dict):
        return category.get("key") or category.get("name")
    return None


def normalize_lifecycle(issue: dict[str, Any], authority: str | None) -> dict[str, Any]:
    labels = label_names(issue.get("labels"))
    lifecycle_labels = sorted(label for label in labels if label in LIFECYCLE_LABELS)
    status = issue.get("status")
    warnings: list[str] = []

    if authority is None:
        if isinstance(status, dict) and status.get("name"):
            warnings.append("no project policy selected; native status is shown as a raw fact")
            return {
                "authority": "none",
                "state": status["name"],
                "category": _status_category(status) or "unknown",
                "state_kind": "known",
                "conflicts": [],
                "source": "raw_native_status",
                "warnings": warnings,
            }
        warnings.append("no project policy selected; native status missing")
        return {
            "authority": "none",
            "state": "unknown",
            "category": "unknown",
            "state_kind": "unknown",
            "conflicts": [],
            "source": "raw_native_status",
            "warnings": warnings,
        }

    if authority == "labels":
        if len(lifecycle_labels) == 1:
            label = lifecycle_labels[0]
            state, category = LIFECYCLE_LABELS[label]
            native_state = issue.get("state")
            terminal = label in {
                "devflow:status/done",
                "devflow:status/not-planned",
                "devflow:status/duplicate",
            }
            drift: list[str] = []
            if native_state not in {"open", "closed"}:
                drift.append("native issue state is missing or unknown")
            elif terminal and native_state == "open":
                drift.append("open issue has terminal lifecycle label %s" % label)
            elif not terminal and native_state == "closed":
                drift.append("closed issue has non-terminal lifecycle label %s" % label)
            if drift:
                warnings.extend(drift)
            return {
                "authority": "labels",
                "state": state,
                "category": category,
                "state_kind": "drift" if drift else "known",
                "conflicts": [],
                "drift": drift,
                "native_issue_state": native_state,
                "source": "labels",
                "warnings": warnings,
            }
        if len(lifecycle_labels) > 1:
            short = ", ".join(label.rsplit("/", 1)[-1] for label in lifecycle_labels)
            return {
                "authority": "labels",
                "state": "unknown",
                "category": "unknown",
                "state_kind": "conflict",
                "conflicts": ["multiple lifecycle labels: %s" % short],
                "source": "labels",
                "warnings": warnings,
            }
        if isinstance(status, dict) and status.get("name"):
            warnings.append("native status present but labels authority configured; ignored")
        return {
            "authority": "labels",
            "state": "unknown",
            "category": "unknown",
            "state_kind": "unknown",
            "conflicts": [],
            "source": "labels",
            "warnings": warnings,
        }

    if isinstance(status, dict) and status.get("name"):
        if lifecycle_labels:
            warnings.append("lifecycle labels present but native_status authority configured; ignored")
        return {
            "authority": "native_status",
            "state": status["name"],
            "category": _status_category(status) or "unknown",
            "state_kind": "known",
            "conflicts": [],
            "source": "native_status",
            "warnings": warnings,
        }
    warnings.append("native status missing; lifecycle state unknown")
    return {
        "authority": "native_status",
        "state": "unknown",
        "category": "unknown",
        "state_kind": "unknown",
        "conflicts": [],
        "source": "native_status",
        "warnings": warnings,
    }


def normalize_issue_type(issue: dict[str, Any]) -> dict[str, Any]:
    issue_type = issue.get("issue_type") or issue.get("type")
    if isinstance(issue_type, dict) and issue_type.get("name"):
        return {"value": issue_type["name"], "state": "known", "source": "native_issue_type"}
    return {
        "value": None,
        "state": "unknown",
        "source": "native_issue_type",
        "evidence": "issue type missing or unavailable",
    }


def _field_name(item: dict[str, Any]) -> str | None:
    for key in ("issue_field_name", "field_name", "name"):
        value = item.get(key)
        if isinstance(value, str):
            return value
    field = item.get("field")
    if isinstance(field, dict) and isinstance(field.get("name"), str):
        return field["name"]
    return None


def _field_values(item: dict[str, Any]) -> list[Any]:
    option = item.get("single_select_option")
    if isinstance(option, dict) and option.get("name") is not None:
        return [option["name"]]
    multi = item.get("multi_select_options")
    if isinstance(multi, list):
        return [entry.get("name") for entry in multi if isinstance(entry, dict) and entry.get("name") is not None]
    value = item.get("value")
    if isinstance(value, list):
        return value
    if value is not None:
        return [value]
    return []


def _canonical_risk_options(classification: dict[str, Any]) -> dict[str, str]:
    configured = classification.get("risk_options") or {}
    mapping: dict[str, str] = {}
    for key, canonical in (
        ("lightweight", "Lightweight"),
        ("standard", "Standard"),
        ("high", "High-risk"),
    ):
        raw = configured.get(key)
        if isinstance(raw, str) and raw.strip():
            mapping[raw.strip().casefold()] = canonical
    return mapping


def normalize_risk(
    config: ConfigResult,
    issue: dict[str, Any],
    field_values: Any = None,
    field_error: DevflowError | None = None,
) -> dict[str, Any]:
    classification = ((config.effective or {}).get("classification") or {}) if config.valid else {}
    mode = classification.get("mode")
    labels = label_names(issue.get("labels"))

    if mode == "labels":
        risk_labels = sorted(label for label in labels if label.startswith("devflow:risk/"))
        if len(risk_labels) == 1:
            label = risk_labels[0]
            canonical = RISK_LABELS.get(label)
            if canonical is None:
                return {
                    "mode": "labels",
                    "value": None,
                    "raw_value": label,
                    "raw_values": [label],
                    "state": "unknown",
                    "source": "labels",
                    "evidence": "risk label is not in the canonical risk label set",
                }
            return {
                "mode": "labels",
                "value": canonical,
                "raw_value": label,
                "raw_values": [label],
                "state": "known",
                "source": "labels",
                "evidence": label,
            }
        if len(risk_labels) > 1:
            return {
                "mode": "labels",
                "value": None,
                "raw_value": None,
                "raw_values": risk_labels,
                "state": "conflict",
                "source": "labels",
                "evidence": "multiple risk labels: %s" % ", ".join(risk_labels),
            }
        return {
            "mode": "labels",
            "value": None,
            "raw_value": None,
            "raw_values": [],
            "state": "unknown",
            "source": "labels",
            "evidence": "no configured risk label",
        }

    if mode != "native_fields":
        return {
            "mode": mode,
            "value": None,
            "raw_value": None,
            "raw_values": [],
            "state": "unknown",
            "source": "config",
            "evidence": "classification mode is missing or invalid",
        }

    field_name = classification.get("risk_field")
    if field_error is not None:
        return {
            "mode": "native_fields",
            "value": None,
            "raw_value": None,
            "raw_values": [],
            "state": "unavailable",
            "source": "native_fields",
            "evidence": "%s: %s" % (field_error.code, field_error.message),
        }
    if not isinstance(field_values, list):
        return {
            "mode": "native_fields",
            "value": None,
            "raw_value": None,
            "raw_values": [],
            "state": "unknown",
            "source": "native_fields",
            "evidence": "issue field values unavailable",
        }

    matches = [
        item for item in field_values
        if isinstance(item, dict) and isinstance(_field_name(item), str) and _field_name(item).casefold() == str(field_name).casefold()
    ]
    if not matches:
        return {
            "mode": "native_fields",
            "value": None,
            "raw_value": None,
            "raw_values": [],
            "state": "unknown",
            "source": "native_fields",
            "evidence": "configured risk field is missing",
        }
    values: list[Any] = []
    for item in matches:
        values.extend(_field_values(item))
    unique: list[Any] = []
    for value in values:
        if value not in unique:
            unique.append(value)
    if len(unique) != 1:
        return {
            "mode": "native_fields",
            "value": None,
            "raw_value": None,
            "raw_values": unique,
            "state": "conflict" if len(unique) > 1 else "unknown",
            "source": "native_fields",
            "evidence": "field %s has no single value" % field_name,
        }
    raw_value = unique[0]
    mapping = _canonical_risk_options(classification)
    canonical = mapping.get(str(raw_value).strip().casefold()) if raw_value is not None else None
    if canonical is None:
        return {
            "mode": "native_fields",
            "value": None,
            "raw_value": raw_value,
            "raw_values": [raw_value],
            "state": "unknown",
            "source": "native_fields",
            "evidence": "value %r is not one of the configured risk_options" % raw_value,
        }
    return {
        "mode": "native_fields",
        "value": canonical,
        "raw_value": raw_value,
        "raw_values": [raw_value],
        "state": "known",
        "source": "native_fields",
        "evidence": "field %s mapped by configured risk_options" % field_name,
    }

def normalize_dependencies(
    blocked_by: Any,
    blocking: Any,
    error: DevflowError | None = None,
    complete: bool = True,
) -> dict[str, Any]:
    if error is not None:
        return {
            "state": "unknown",
            "state_kind": "unavailable",
            "blocked_by": [],
            "blocking": [],
            "complete": False,
            "error": error.to_dict(),
        }
    if not isinstance(blocked_by, list) or not isinstance(blocking, list):
        return {
            "state": "unknown",
            "state_kind": "unavailable",
            "blocked_by": [],
            "blocking": [],
            "complete": False,
            "error": {"code": "PARSE_ERROR", "message": "dependency response was not a list", "detail": {}},
        }
    if not complete:
        return {
            "state": "unknown",
            "state_kind": "incomplete",
            "blocked_by": [_issue_summary(issue) for issue in blocked_by],
            "blocking": [_issue_summary(issue) for issue in blocking],
            "complete": False,
            "error": {"code": "INCOMPLETE", "message": "dependency collection was truncated or incomplete", "detail": {}},
        }
    return {
        "state": "known",
        "state_kind": "known",
        "blocked_by": [_issue_summary(issue) for issue in blocked_by],
        "blocking": [_issue_summary(issue) for issue in blocking],
        "complete": True,
    }


def normalize_sub_issues(
    sub_issues: Any,
    error: DevflowError | None = None,
    complete: bool = True,
) -> dict[str, Any]:
    if error is not None:
        return {
            "state": "unknown",
            "state_kind": "unavailable",
            "total": None,
            "completed": None,
            "items": [],
            "complete": False,
            "error": error.to_dict(),
        }
    if not isinstance(sub_issues, list):
        return {
            "state": "unknown",
            "state_kind": "unavailable",
            "total": None,
            "completed": None,
            "items": [],
            "complete": False,
            "error": {"code": "PARSE_ERROR", "message": "sub-issues response was not a list", "detail": {}},
        }
    items = [_issue_summary(issue) for issue in sub_issues]
    completed = sum(1 for issue in sub_issues if isinstance(issue, dict) and issue.get("state") == "closed")
    if not complete:
        return {
            "state": "unknown",
            "state_kind": "incomplete",
            "total": None,
            "completed": None,
            "items": items,
            "complete": False,
            "error": {"code": "INCOMPLETE", "message": "sub-issue collection was truncated or incomplete", "detail": {}},
        }
    return {
        "state": "known",
        "state_kind": "known",
        "total": len(items),
        "completed": completed,
        "items": items,
        "complete": True,
    }


def normalize_milestone(issue: dict[str, Any]) -> dict[str, Any]:
    if "milestone" not in issue:
        return {"state": "unknown", "value": None, "evidence": "milestone field missing"}
    milestone = issue.get("milestone")
    if milestone is None:
        return {"state": "none", "value": None, "evidence": "no milestone"}
    if not isinstance(milestone, dict):
        return {"state": "unknown", "value": None, "evidence": "milestone response invalid"}
    return {
        "state": "known",
        "value": {
            "number": milestone.get("number"),
            "title": milestone.get("title"),
            "state": milestone.get("state"),
            "due_on": milestone.get("due_on"),
        },
        "evidence": "native milestone",
    }


def normalize_issue(
    issue: dict[str, Any],
    config: ConfigResult,
    field_values: Any = None,
    field_error: DevflowError | None = None,
    blocked_by: Any = None,
    blocking: Any = None,
    dependencies_error: DevflowError | None = None,
    dependencies_complete: bool = True,
    sub_issues: Any = None,
    sub_issues_error: DevflowError | None = None,
    sub_issues_complete: bool = True,
) -> dict[str, Any]:
    authority = ((config.effective or {}).get("lifecycle_authority")) if config.valid else None
    lifecycle = normalize_lifecycle(issue, authority)
    issue_type = normalize_issue_type(issue)
    risk = normalize_risk(config, issue, field_values, field_error)
    dependencies = normalize_dependencies(blocked_by, blocking, dependencies_error, dependencies_complete)
    sub = normalize_sub_issues(sub_issues, sub_issues_error, sub_issues_complete)
    milestone = normalize_milestone(issue)

    warnings: list[str] = list(lifecycle.get("warnings", []))
    if issue_type["state"] != "known":
        warnings.append("issue type unknown; do not infer it from labels")
    if risk["state"] != "known":
        warnings.append("risk %s; authority is %s" % (risk["state"], risk["mode"]))
    if dependencies["state"] != "known":
        warnings.append("dependencies unknown; not treated as empty")
    if sub["state"] != "known":
        warnings.append("sub-issues unknown; not treated as zero")
    if milestone["state"] == "unknown":
        warnings.append("milestone unknown")

    unknown_facts: list[str] = []
    if lifecycle.get("state_kind") != "known":
        unknown_facts.append("lifecycle")
    if issue_type["state"] != "known":
        unknown_facts.append("type")
    if risk["state"] != "known":
        unknown_facts.append("risk")
    if dependencies["state"] != "known":
        unknown_facts.append("dependencies")
    if sub["state"] != "known":
        unknown_facts.append("sub_issues")
    if milestone["state"] == "unknown":
        unknown_facts.append("milestone")

    return {
        "number": issue.get("number"),
        "title": issue.get("title"),
        "issue_state": issue.get("state"),
        "url": issue.get("html_url"),
        "updated_at": issue.get("updated_at"),
        "labels": label_names(issue.get("labels")),
        "lifecycle": lifecycle,
        "type": issue_type,
        "risk": risk,
        "milestone": milestone,
        "dependencies": dependencies,
        "sub_issues": sub,
        "unknown_facts": unknown_facts,
        "warnings": warnings,
    }
