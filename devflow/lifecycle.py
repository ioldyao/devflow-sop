"""Lifecycle and classification mappings shared by read and write paths.

This module maps canonical lifecycle/risk values to GitHub native statuses,
fields, labels, and close/reopen state. It does not decide whether an issue is
ready and it never chooses an authority on the caller's behalf.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any

from .config import ConfigResult
from .errors import POLICY_REFUSED, DevflowError
from .normalize import LIFECYCLE_LABELS, RISK_LABELS, label_names

STATUS_VALUES = (
    "Backlog",
    "Todo",
    "In progress",
    "In review",
    "Done",
    "Not planned",
    "Duplicate",
)
OPEN_STATUSES = frozenset({"Backlog", "Todo", "In progress", "In review"})
TERMINAL_STATUSES = frozenset({"Done", "Not planned", "Duplicate"})
RISK_VALUES = ("Lightweight", "Standard", "High-risk")

STATUS_TO_LABEL = {state: label for label, (state, _category) in LIFECYCLE_LABELS.items()}
RISK_TO_LABEL = {value: label for label, value in RISK_LABELS.items()}

LIFECYCLE_LABEL_DEFINITIONS = {
    "devflow:status/backlog": ("6e7781", "Captured but not ready"),
    "devflow:status/todo": ("0969da", "Ready or planned"),
    "devflow:status/in-progress": ("bf8700", "Design, planning, or implementation"),
    "devflow:status/in-review": ("8250df", "Review or validation"),
    "devflow:status/done": ("1a7f37", "Integrated and closed as completed"),
    "devflow:status/not-planned": ("cf222e", "Rejected or obsolete; closed as not planned"),
    "devflow:status/duplicate": ("6e7781", "Duplicate; closed with a duplicate reference"),
}
RISK_LABEL_DEFINITIONS = {
    "devflow:risk/lightweight": ("2da44e", "Lightweight risk"),
    "devflow:risk/standard": ("bf8700", "Standard risk"),
    "devflow:risk/high": ("cf222e", "High-risk change"),
}

SNAPSHOT_HEADING = "## Current snapshot"
HEADING_RE = re.compile(r"^##\s+", re.MULTILINE)


def validate_status(value: str) -> str:
    if value not in STATUS_VALUES:
        raise DevflowError(
            POLICY_REFUSED,
            "unknown lifecycle status",
            {"status": value, "allowed": list(STATUS_VALUES)},
        )
    return value


def validate_risk(value: str) -> str:
    if value not in RISK_VALUES:
        raise DevflowError(
            POLICY_REFUSED,
            "unknown risk value",
            {"risk": value, "allowed": list(RISK_VALUES)},
        )
    return value


def status_state(status: str) -> tuple[str, str | None]:
    validate_status(status)
    if status == "Done":
        return "closed", "completed"
    if status == "Not planned":
        return "closed", "not_planned"
    if status == "Duplicate":
        return "closed", "duplicate"
    return "open", None


def label_catalog(config: ConfigResult) -> list[dict[str, Any]]:
    """Return the labels the configured Compatible tier needs.

    Only the selected classification mode contributes risk labels. Installed
    labels are never overwritten; the caller checks and preserves them.
    """
    if not config.valid or not config.effective:
        raise DevflowError(POLICY_REFUSED, "configuration is required to preview labels", {"path": config.path})
    effective = config.effective
    if effective["lifecycle_authority"] != "labels":
        return []
    catalog: list[dict[str, Any]] = []
    for name, (state, _category) in LIFECYCLE_LABELS.items():
        color, description = LIFECYCLE_LABEL_DEFINITIONS[name]
        catalog.append(
            {
                "name": name,
                "color": color,
                "description": description,
                "kind": "lifecycle",
                "canonical": state,
            }
        )
    if effective["classification"]["mode"] == "labels":
        risk_names = {
            option: label for label, option in RISK_LABELS.items()
        }
        for canonical, name in risk_names.items():
            color, description = RISK_LABEL_DEFINITIONS[name]
            catalog.append(
                {
                    "name": name,
                    "color": color,
                    "description": description,
                    "kind": "risk",
                    "canonical": canonical,
                }
            )
    return catalog


def lifecycle_label_transition(labels: Any, status: str) -> dict[str, Any]:
    """Plan a Compatible-mode transition for one issue's labels.

    Removes every lifecycle label except the target and returns the state the
    issue must have. Unrelated labels are not touched.
    """
    validate_status(status)
    current = label_names(labels)
    current_lifecycle = [label for label in current if label in LIFECYCLE_LABELS]
    target = STATUS_TO_LABEL[status]
    remove = sorted(label for label in current_lifecycle if label != target)
    add = [] if target in current_lifecycle else [target]
    state, reason = status_state(status)
    return {
        "target_label": target,
        "add": add,
        "remove": remove,
        "state": state,
        "state_reason": reason,
    }


def risk_label_transition(labels: Any, risk: str, mode: str) -> dict[str, Any]:
    validate_risk(risk)
    if mode != "labels":
        return {"add": [], "remove": []}
    target = RISK_TO_LABEL[risk]
    current = [label for label in label_names(labels) if label in RISK_LABELS]
    return {
        "target_label": target,
        "add": [] if target in current else [target],
        "remove": sorted(label for label in current if label != target),
    }


def body_sha256(body: str) -> str:
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def replace_snapshot(body: str, snapshot: str) -> str:
    """Replace only the ``## Current snapshot`` section.

    Everything before and after the section is preserved. If the heading does
    not exist, the section is appended. The snapshot text is treated as opaque
    human-readable markdown.
    """
    if not isinstance(snapshot, str):
        raise DevflowError(POLICY_REFUSED, "snapshot must be text", {})
    text = snapshot.strip()
    section = SNAPSHOT_HEADING + "\n\n" + text + "\n"
    match = re.search(r"(?m)^##\s+Current snapshot\s*$", body)
    if not match:
        prefix = body.rstrip()
        if prefix:
            return prefix + "\n\n" + section
        return section
    start = match.start()
    rest = body[match.end():]
    next_match = HEADING_RE.search(rest)
    if next_match:
        end = match.end() + next_match.start()
        suffix = body[end:]
        if not suffix.startswith("\n"):
            suffix = "\n" + suffix
        return body[:start].rstrip() + ("\n\n" if body[:start].strip() else "") + section + suffix.lstrip("\n")
    return body[:start].rstrip() + ("\n\n" if body[:start].strip() else "") + section
