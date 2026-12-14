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
SNAPSHOT_HEADING_RE = re.compile(
    r"^##[ \t]+Current snapshot(?:[ \t]*\([^)\n]*\))?[ \t]*$",
    re.IGNORECASE,
)
SECTION_END_HEADING_RE = re.compile(r"^#{1,2}[ \t]+")
FENCE_RE = re.compile(r"^[ \t]*(`{3,}|~{3,})(.*)$")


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
    """Return the labels the configured authorities need.

    Lifecycle labels are required only when lifecycle authority is ``labels``.
    Risk labels are required only when classification mode is ``labels``. The
    two decisions are independent, so native lifecycle + risk labels and
    label lifecycle + native fields are both valid.
    """
    if not config.valid or not config.effective:
        raise DevflowError(POLICY_REFUSED, "configuration is required to preview labels", {"path": config.path})
    effective = config.effective
    catalog: list[dict[str, Any]] = []
    if effective["lifecycle_authority"] == "labels":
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


def _scan_heading_offsets(
    body: str, heading_re: re.Pattern[str]
) -> tuple[list[tuple[int, int]], bool]:
    """Find heading lines outside fenced code blocks.

    Returns offsets and whether every opened fence was closed. Fence closing
    requires the same character, at least the opening length, and only spaces
    after the marker.
    """
    offsets: list[tuple[int, int]] = []
    fence_char: str | None = None
    fence_length = 0
    position = 0
    for line in body.splitlines(keepends=True):
        plain = line.rstrip("\r\n")
        if fence_char is None:
            fence_match = FENCE_RE.match(plain)
            if fence_match:
                marker = fence_match.group(1)
                fence_char = marker[0]
                fence_length = len(marker)
            elif heading_re.match(plain):
                offsets.append((position, position + len(line)))
        else:
            close_re = re.compile(
                r"^[ \t]*%s{%d,}[ \t]*$" % (re.escape(fence_char), fence_length)
            )
            if close_re.match(plain):
                fence_char = None
                fence_length = 0
        position += len(line)
    return offsets, fence_char is None


def extract_snapshot_section(body: str) -> str | None:
    """Return the text of the single Current snapshot section, if unambiguous."""
    if not isinstance(body, str):
        return None
    candidates, closed = _scan_heading_offsets(body, SNAPSHOT_HEADING_RE)
    if not closed or len(candidates) != 1:
        return None
    _start, heading_end = candidates[0]
    next_headings, next_closed = _scan_heading_offsets(body, SECTION_END_HEADING_RE)
    if not next_closed:
        return None
    next_headings = [offset for offset in next_headings if offset[0] >= heading_end]
    end = next_headings[0][0] if next_headings else len(body)
    return body[heading_end:end].strip()


def parse_snapshot_section(body: str) -> dict[str, Any] | None:
    """Parse only the devflow structured snapshot; opaque prose remains unknown."""
    text = extract_snapshot_section(body)
    if not text:
        return None
    values: dict[str, Any] = {}
    labels = {
        "completed": "completed",
        "remaining": "remaining",
        "blockers": "blockers",
        "next": "next",
        "checkpoint": "checkpoint_sha",
        "manifest": "manifest_sha",
        "branch": "branch",
        "status": "status",
        "owner": "owner",
        "handoff": "handoff",
    }
    for line in text.splitlines():
        candidate = re.sub(r"^\s*(?:[-*+]|\d+\.)\s+", "", line)
        if ":" not in candidate:
            continue
        key, value = candidate.split(":", 1)
        normalized = key.strip().strip("*_` ").casefold().replace(" ", "_")
        if normalized in labels:
            values[labels[normalized]] = value.strip().strip("*_` ")
    if not values:
        return None
    for key in ("completed", "remaining", "blockers"):
        if key in values:
            values[key] = [
                item.strip()
                for item in re.split(r"[,;]", values[key])
                if item.strip()
            ]
    return values


def format_snapshot_section(
    recovery: dict[str, Any],
    *,
    status: str | None = None,
    owner: str | None = None,
    extra_lines: list[str] | None = None,
) -> str:
    """Render the canonical structured snapshot consumed by resume drift checks.

    List values are emitted comma-separated on one labeled line so the parser
    recovers exactly the same completed/remaining/blockers items.
    """
    if not isinstance(recovery, dict):
        raise DevflowError(POLICY_REFUSED, "recovery must be an object", {})
    lines: list[str] = []
    if status:
        lines.append("Status: %s" % status)
    if owner:
        lines.append("Owner: %s" % owner)
    for label, key in (
        ("Completed", "completed"),
        ("Remaining", "remaining"),
        ("Blockers", "blockers"),
    ):
        value = recovery.get(key)
        if isinstance(value, list):
            rendered = ", ".join(str(item).strip() for item in value if str(item).strip())
            if rendered:
                lines.append("%s: %s" % (label, rendered))
    next_value = recovery.get("next")
    if next_value:
        lines.append("Next: %s" % str(next_value).strip())
    for line in extra_lines or []:
        lines.append(str(line))
    if not lines:
        raise DevflowError(POLICY_REFUSED, "snapshot cannot be empty", {})
    return "\n".join(lines)


def replace_snapshot(body: str, snapshot: str) -> str:
    """Replace the single supported ``## Current snapshot`` section.

    The heading may carry a parenthetical date or qualifier. Headings inside
    fenced code blocks are ignored. Zero or multiple candidates are refused;
    the function never guesses which section to replace. Unrelated sections
    are preserved byte-for-byte outside the replaced section.
    """
    if not isinstance(snapshot, str):
        raise DevflowError(POLICY_REFUSED, "snapshot must be text", {})
    candidates, closed = _scan_heading_offsets(body, SNAPSHOT_HEADING_RE)
    if not closed:
        raise DevflowError(
            POLICY_REFUSED,
            "a code fence is unclosed; snapshot replacement boundary is ambiguous",
            {"reason": "snapshot_fence_unclosed"},
        )
    if not candidates:
        raise DevflowError(
            POLICY_REFUSED,
            "no unique Current snapshot section was found; use --body for an explicit full-body update",
            {"reason": "snapshot_section_missing"},
        )
    if len(candidates) > 1:
        raise DevflowError(
            POLICY_REFUSED,
            "multiple Current snapshot sections were found; refusing automatic replacement",
            {"reason": "snapshot_section_ambiguous", "count": len(candidates)},
        )
    start, heading_end = candidates[0]
    next_headings, next_closed = _scan_heading_offsets(body, SECTION_END_HEADING_RE)
    if not next_closed:
        raise DevflowError(
            POLICY_REFUSED,
            "a code fence is unclosed; snapshot section boundary is ambiguous",
            {"reason": "snapshot_fence_unclosed"},
        )
    next_headings = [offset for offset in next_headings if offset[0] >= heading_end]
    end = next_headings[0][0] if next_headings else len(body)
    section = SNAPSHOT_HEADING + "\n\n" + snapshot.strip() + "\n"
    prefix = body[:start].rstrip()
    suffix = body[end:].lstrip("\r\n")
    result = (prefix + "\n\n" if prefix else "") + section
    if suffix:
        result += "\n" + suffix
    return result
