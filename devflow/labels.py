"""Compatible-tier label setup.

Preview is read-only. Ensure creates only missing labels, preserves every
existing definition, and reads back each created label. It never overwrites
or deletes a label.
"""

from __future__ import annotations

from typing import Any

from .config import ConfigResult
from .errors import CAPABILITY_MISSING, CONFLICT, POLICY_REFUSED, RESULT_UNKNOWN, DevflowError
from .identity import IdentityResult
from .lifecycle import label_catalog
from .outcomes import WriteReport
from .transport import Transport
from .write_safety import preflight_write, repository_labels


def _classify_existing(spec: dict[str, Any], found: dict[str, Any]) -> str:
    color = found.get("color")
    description = found.get("description")
    if not isinstance(color, str) or not isinstance(description, str):
        return "unknown"
    if color.casefold() == spec["color"].casefold() and description == spec["description"]:
        return "none"
    if color.casefold() != spec["color"].casefold() and description == spec["description"]:
        return "color_only"
    return "semantic"


def preview_labels(
    transport: Transport,
    identity: IdentityResult,
    config: ConfigResult,
) -> dict[str, Any]:
    catalog = label_catalog(config)
    if not catalog:
        return {
            "ok": True,
            "operation": "labels.preview",
            "applicable": False,
            "reason": "no configured authority is label-based; no label setup is required",
            "repository": identity.repository,
            "items": [],
            "complete": True,
            "warnings": [],
        }
    paginated = repository_labels(transport, identity.repository["full_name"])
    existing = {
        item["name"].casefold(): item
        for item in paginated.items
        if isinstance(item, dict) and isinstance(item.get("name"), str)
    }
    items: list[dict[str, Any]] = []
    for spec in catalog:
        found = existing.get(spec["name"].casefold())
        item = dict(spec)
        if found is None:
            item["state"] = "missing"
            item["action"] = "create"
            item["conflict_type"] = "none"
            item["existing"] = None
        else:
            conflict_type = _classify_existing(spec, found)
            item["state"] = "exists"
            item["action"] = "preserve"
            item["conflict_type"] = conflict_type
            item["existing"] = {
                "name": found.get("name"),
                "color": found.get("color"),
                "description": found.get("description"),
            }
            if conflict_type != "none":
                item["definition_differs"] = True
        items.append(item)
    warnings = []
    if not paginated.complete:
        warnings.append("label list is incomplete; missing labels cannot be confirmed")
    return {
        "ok": True,
        "operation": "labels.preview",
        "applicable": True,
        "repository": identity.repository,
        "items": items,
        "missing": [item["name"] for item in items if item["state"] == "missing"],
        "conflicts": [
            item["name"]
            for item in items
            if item.get("conflict_type") in {"semantic", "unknown"}
        ],
        "complete": paginated.complete,
        "warnings": warnings,
    }


def ensure_labels(
    transport: Transport,
    identity: IdentityResult,
    config: ConfigResult,
    authorized: bool,
    accept_existing_definitions: bool = False,
) -> dict[str, Any]:
    catalog = label_catalog(config)
    if not catalog:
        raise DevflowError(
            POLICY_REFUSED,
            "no configured authority uses labels; nothing to ensure",
            {"lifecycle_authority": (config.effective or {}).get("lifecycle_authority")},
        )
    authorization = preflight_write(transport, identity, config, authorized, "labels")
    preview = preview_labels(transport, identity, config)
    if not preview["complete"]:
        raise DevflowError(
            CAPABILITY_MISSING,
            "cannot confirm missing labels because the repository label list is incomplete",
            {"warnings": preview["warnings"]},
        )
    conflicting = [
        item
        for item in preview["items"]
        if item.get("conflict_type") in {"semantic", "unknown"}
    ]
    if conflicting and not accept_existing_definitions:
        raise DevflowError(
            CONFLICT,
            "existing label definitions conflict semantically; explicitly accept or resolve them before setup",
            {
                "conflicts": [
                    {
                        "name": item["name"],
                        "conflict_type": item["conflict_type"],
                        "existing": item["existing"],
                    }
                    for item in conflicting
                ]
            },
        )
    report = WriteReport(
        operation="labels.ensure",
        target=identity.repository,
        requested={"create": preview["missing"]},
        evidence={
            "authorization": authorization.to_dict(),
            "preview": preview,
            "accepted_definition_conflicts": [
                {"name": item["name"], "conflict_type": item["conflict_type"]}
                for item in conflicting
            ]
            if accept_existing_definitions
            else [],
        },
    )
    if conflicting:
        report.warnings.append(
            "existing label definitions were preserved after explicit acceptance; they were not overwritten"
        )
    for item in preview["items"]:
        if item["state"] == "exists":
            report.mark_verified("preserved:%s" % item["existing"]["name"])
            if item.get("conflict_type") == "color_only":
                report.warnings.append(
                    "label %s differs only in color; existing definition was preserved" % item["name"]
                )
    attempted: set[str] = set()
    stopped_at: str | None = None
    for spec in preview["items"]:
        if spec["state"] != "missing":
            continue
        attempted.add(spec["name"])
        label = {
            "name": spec["name"],
            "color": spec["color"],
            "description": spec["description"],
        }
        try:
            transport.create_label(
                identity.repository["full_name"].split("/", 1)[0],
                identity.repository["full_name"].split("/", 1)[1],
                label,
            )
        except DevflowError as exc:
            report.evidence.setdefault("errors", []).append(
                {"label": spec["name"], "error": exc.to_dict()}
            )
            stopped_at = spec["name"]
            if exc.code == RESULT_UNKNOWN:
                report.evidence.setdefault("unknown_operations", []).append(spec["name"])
            else:
                report.evidence.setdefault("failed_operations", []).append(spec["name"])
            break
    try:
        after = repository_labels(transport, identity.repository["full_name"])
        after_names = {
            item["name"].casefold()
            for item in after.items
            if isinstance(item, dict) and isinstance(item.get("name"), str)
        }
        complete = after.complete
    except DevflowError as exc:
        after_names = set()
        complete = False
        report.warnings.append("post-write label read failed: %s" % exc.code)
    for name in preview["missing"]:
        if name not in attempted:
            report.mark_not_attempted("created:%s" % name)
        elif not complete:
            report.mark_unverified("created:%s" % name)
        elif name.casefold() in after_names:
            report.mark_verified("created:%s" % name)
        else:
            report.mark_failed("created:%s" % name)
    report.evidence["after"] = {
        "labels": sorted(after_names),
        "complete": complete,
        "stopped_at": stopped_at,
    }
    return report.to_dict()
