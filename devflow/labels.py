"""Compatible-tier label setup.

Preview is read-only. Ensure creates only missing labels, preserves every
existing definition, and reads back each created label. It never overwrites
or deletes a label.
"""

from __future__ import annotations

from typing import Any

from .config import ConfigResult
from .errors import CAPABILITY_MISSING, POLICY_REFUSED, RESULT_UNKNOWN, DevflowError
from .identity import IdentityResult
from .lifecycle import label_catalog
from .outcomes import WriteReport
from .transport import Transport
from .write_safety import preflight_write, repository_labels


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
            "reason": "configured lifecycle authority is not labels; no Compatible label setup is required",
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
            item["existing"] = None
        else:
            item["state"] = "exists"
            item["action"] = "preserve"
            item["existing"] = {
                "name": found.get("name"),
                "color": found.get("color"),
                "description": found.get("description"),
            }
            if (
                str(found.get("color") or "").casefold() != spec["color"].casefold()
                or str(found.get("description") or "") != spec["description"]
            ):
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
        "complete": paginated.complete,
        "warnings": warnings,
    }


def ensure_labels(
    transport: Transport,
    identity: IdentityResult,
    config: ConfigResult,
    authorized: bool,
) -> dict[str, Any]:
    if (config.effective or {}).get("lifecycle_authority") != "labels":
        raise DevflowError(
            POLICY_REFUSED,
            "Compatible label setup requires lifecycle_authority labels",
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
    report = WriteReport(
        operation="labels.ensure",
        target=identity.repository,
        requested={"create": preview["missing"]},
        evidence={"authorization": authorization.to_dict(), "preview": preview},
    )
    existing = {item["name"].casefold() for item in preview["items"] if item["state"] == "exists"}
    for name in sorted(existing):
        report.mark_verified("preserved:%s" % name)
    for spec in preview["items"]:
        if spec["state"] != "missing":
            continue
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
            if exc.code != RESULT_UNKNOWN:
                report.mark_failed("created:%s" % spec["name"])
                report.evidence.setdefault("errors", []).append(
                    {"label": spec["name"], "error": exc.to_dict()}
                )
                continue
            report.evidence.setdefault("unknown_operations", []).append(
                {"label": spec["name"], "error": exc.to_dict()}
            )
    # Read back once after all creates. A created label must be present.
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
        if not complete:
            report.mark_unverified("created:%s" % name)
        elif name.casefold() in after_names:
            report.mark_verified("created:%s" % name)
        elif "created:%s" % name not in report.failed:
            report.mark_failed("created:%s" % name)
    report.evidence["after"] = {
        "labels": sorted(after_names),
        "complete": complete,
    }
    return report.to_dict()
