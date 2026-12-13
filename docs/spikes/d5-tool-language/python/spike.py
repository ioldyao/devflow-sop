#!/usr/bin/env python3
"""D5 throwaway spike: Python 3 stdlib implementation.

This is experiment code, not the production devflow tool. It exists only to
compare Python 3 stdlib with shell + jq on identical local fixtures.
"""
import json
import sys
from pathlib import Path

ALLOWED_CONFIG_KEYS = {
    "schema",
    "repository",
    "docs",
    "classification",
    "board",
    "providers",
    "lifecycle_authority",
}
LIFECYCLE_LABELS = {
    "devflow:status/backlog": ("Backlog", "backlog"),
    "devflow:status/todo": ("Todo", "planned"),
    "devflow:status/in-progress": ("In progress", "started"),
    "devflow:status/in-review": ("In review", "started"),
    "devflow:status/done": ("Done", "completed"),
    "devflow:status/not-planned": ("Not planned", "not_planned"),
    "devflow:status/duplicate": ("Duplicate", "duplicate"),
}


def load_json(path):
    try:
        with Path(path).open(encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        print("error: %s: %s" % (path, exc), file=sys.stderr)
        raise SystemExit(2)


def validate_config(data):
    errors = []
    warnings = []
    if not isinstance(data, dict):
        return {"valid": False, "errors": ["config root must be an object"], "warnings": [], "normalized": None}

    if "schema" not in data:
        errors.append("missing schema")
    elif data.get("schema") != "devflow.project/v1":
        errors.append("invalid schema: %s" % data.get("schema"))

    repo = data.get("repository")
    if not isinstance(repo, dict):
        errors.append("missing repository")
        repo = {}
    if not repo.get("id"):
        errors.append("missing repository.id")
    if not repo.get("full_name"):
        errors.append("missing repository.full_name")
    if not repo.get("integration_branch"):
        errors.append("missing repository.integration_branch")

    if data.get("lifecycle_authority") not in {"native_status", "labels"}:
        errors.append("invalid lifecycle_authority: %s" % data.get("lifecycle_authority"))

    classification = data.get("classification")
    if not isinstance(classification, dict):
        errors.append("missing classification")
        classification = {}
    if classification.get("mode") not in {"native_fields", "labels"}:
        errors.append("invalid classification.mode: %s" % classification.get("mode"))

    board = data.get("board")
    if not isinstance(board, dict):
        errors.append("missing board")
        board = {}
    if board.get("tier") not in {"native", "projects", "compatible"}:
        errors.append("invalid board.tier: %s" % board.get("tier"))

    for key in sorted(set(data) - ALLOWED_CONFIG_KEYS):
        warnings.append("unknown field: %s" % key)

    valid = not errors
    normalized = None
    if valid:
        normalized = {
            "schema": data["schema"],
            "repository": {
                "id": repo["id"],
                "full_name": repo["full_name"],
                "integration_branch": repo["integration_branch"],
            },
            "lifecycle_authority": data["lifecycle_authority"],
            "classification": {"mode": classification["mode"]},
            "board": {"tier": board["tier"]},
            "providers": data.get("providers") or {},
        }
    return {"valid": valid, "errors": errors, "warnings": warnings, "normalized": normalized}


def feature_state(features, name):
    feature = features.get(name)
    if not isinstance(feature, dict):
        return "unknown"
    state = feature.get("state")
    if state not in {"supported", "unsupported", "unauthorized", "unknown", "temporarily_unavailable"}:
        return "unknown"
    return state


def capability_report(caps, config):
    features = caps.get("features") or {}
    states = {name: feature_state(features, name) for name in (
        "planning_statuses",
        "issue_types",
        "issue_fields",
        "sub_issues",
        "dependencies",
        "projects",
        "repository_board",
        "labels",
    )}
    authority = {
        "lifecycle": config.get("lifecycle_authority"),
        "classification": (config.get("classification") or {}).get("mode"),
        "board_tier": (config.get("board") or {}).get("tier"),
    }
    if authority["lifecycle"] == "labels":
        lifecycle_available = states["labels"] == "supported"
    else:
        lifecycle_available = states["planning_statuses"] == "supported"
    task_list_available = states["labels"] == "supported" or states["planning_statuses"] == "supported"
    if states["repository_board"] == "supported":
        board_available = True
    elif states["repository_board"] == "unknown":
        board_available = "unknown"
    else:
        board_available = False
    board_verified = bool((features.get("repository_board") or {}).get("verified"))

    auth = caps.get("auth") or {}
    auth_method = auth.get("method") or "unknown"
    scopes = auth.get("scopes") or []
    evidence = ["scope:%s" % scope for scope in scopes]
    for name in ("issue_fields", "projects", "dependencies"):
        evidence.append("%s:%s" % (name, states[name]))
    if any(states[name] == "unauthorized" for name in ("issue_fields", "projects")):
        permission_state = "partial"
    elif auth_method == "unknown":
        permission_state = "unknown"
    else:
        permission_state = "granted"

    warnings = []
    if states["issue_fields"] == "unauthorized":
        warnings.append(
            "issue_fields unauthorized; configured classification mode is %s; no automatic authority switch"
            % authority["classification"]
        )
    if states["dependencies"] == "temporarily_unavailable":
        warnings.append("dependencies temporarily_unavailable; no authority switch or local emulation")
    if states["projects"] == "unauthorized":
        warnings.append("projects unauthorized; optional Projects disabled; native lifecycle continues")
    if not board_verified:
        warnings.append("repository_board unknown; board not verified")
    if authority["lifecycle"] == "native_status" and not lifecycle_available:
        warnings.append(
            "configured lifecycle authority native_status is unavailable; no automatic switch; explicit config/migration required"
        )

    return {
        "authority": authority,
        "authority_switch": False,
        "board_levels": {
            "lifecycle_available": lifecycle_available,
            "task_list_available": task_list_available,
            "board_available": board_available,
            "board_verified": board_verified,
        },
        "features": states,
        "permission": {
            "auth_method": auth_method,
            "state": permission_state,
            "evidence": evidence,
        },
        "warnings": warnings,
    }


def normalize_issue(issue, config):
    warnings = []
    authority = config.get("lifecycle_authority")
    labels = issue.get("labels") or []
    status = issue.get("status")

    if authority == "labels":
        lifecycle_labels = sorted(label for label in labels if label in LIFECYCLE_LABELS)
        if len(lifecycle_labels) == 1:
            state, category = LIFECYCLE_LABELS[lifecycle_labels[0]]
            conflicts = []
        elif len(lifecycle_labels) > 1:
            state, category = "unknown", "unknown"
            short = ", ".join(label.rsplit("/", 1)[-1] for label in lifecycle_labels)
            conflicts = ["multiple lifecycle labels: %s" % short]
        else:
            state, category, conflicts = "unknown", "unknown", []
            warnings.append("no lifecycle label; lifecycle state unknown")
        if status:
            warnings.append("native status present but labels authority configured; ignored")
    else:
        if isinstance(status, dict) and status.get("name"):
            state = status["name"]
            category = (status.get("category") or {}).get("key") or "unknown"
        else:
            state, category = "unknown", "unknown"
            warnings.append("native status missing; lifecycle state unknown")
        conflicts = []

    issue_type = issue.get("issue_type")
    if isinstance(issue_type, dict) and issue_type.get("name"):
        type_name = issue_type["name"]
    else:
        type_name = "unknown"
        warnings.append("native issue type missing")

    fields = issue.get("issue_fields")
    risk = "unknown"
    if isinstance(fields, list):
        for item in fields:
            if isinstance(item, dict) and item.get("field") == "Risk":
                risk = item.get("value") or "unknown"
                break
        else:
            warnings.append("issue field Risk missing")
    else:
        warnings.append("issue fields missing")

    deps = issue.get("dependencies")
    if isinstance(deps, dict):
        blockers = deps.get("blocked_by") or []
    else:
        blockers = []
        warnings.append("dependencies missing")

    sub = issue.get("sub_issues")
    if isinstance(sub, dict):
        sub_total = sub.get("total") or 0
        sub_completed = sub.get("completed") or 0
    else:
        sub_total = sub_completed = 0
        warnings.append("sub-issues missing")

    pages = ((issue.get("pagination") or {}).get("pages")) or []
    items = sum(len(page.get("comments") or []) for page in pages if isinstance(page, dict))
    complete = bool(pages) and isinstance(pages[-1], dict) and pages[-1].get("has_next") is False

    return {
        "number": issue.get("number"),
        "lifecycle": {
            "authority": authority,
            "state": state,
            "category": category,
            "conflicts": conflicts,
        },
        "type": type_name,
        "risk": risk,
        "labels": labels,
        "blockers": blockers,
        "sub_issues": {"total": sub_total, "completed": sub_completed},
        "pagination": {"pages_read": len(pages), "items": items, "complete": complete},
        "warnings": warnings,
    }


def classify_operation(op):
    response = op.get("response")
    post_read = op.get("post_read")
    parts = op.get("parts")

    if isinstance(parts, list) and parts:
        outcomes = [classify_operation(part)["outcome"] for part in parts]
        if all(outcome == "confirmed_success" for outcome in outcomes):
            outcome = "confirmed_success"
        elif all(outcome == "confirmed_failure" for outcome in outcomes):
            outcome = "confirmed_failure"
        else:
            outcome = "partial_success"
    elif isinstance(response, int):
        if 200 <= response <= 299:
            outcome = "confirmed_success"
        elif 400 <= response <= 499:
            outcome = "confirmed_failure"
        else:
            outcome = "unknown"
    elif op.get("request") == "timeout":
        if isinstance(post_read, dict):
            if "label_present" in post_read:
                outcome = "confirmed_success" if post_read["label_present"] else "confirmed_failure"
            elif post_read.get("status"):
                outcome = "confirmed_success"
            else:
                outcome = "unknown"
        else:
            outcome = "unknown"
    else:
        outcome = "unknown"

    if outcome == "confirmed_success":
        action = "none"
    elif outcome == "partial_success":
        action = "inspect_partial_write"
    elif outcome == "unknown":
        action = "query_remote_before_retry"
    elif response == 403:
        action = "request_authorization"
    else:
        action = "none"
    return {"outcome": outcome, "action": action, "retry": False}


def classify_writes(data):
    operations = []
    warnings = []
    counts = {"confirmed_success": 0, "confirmed_failure": 0, "partial_success": 0, "unknown": 0}
    for op in data.get("operations") or []:
        result = classify_operation(op)
        counts[result["outcome"]] += 1
        operations.append({
            "id": op.get("id"),
            "kind": op.get("kind"),
            "outcome": result["outcome"],
            "action": result["action"],
            "retry": result["retry"],
        })
        if result["outcome"] == "unknown":
            if op.get("kind") == "create_issue":
                warnings.append("%s create result unknown; do not retry blindly" % op.get("id"))
            else:
                warnings.append("%s result unknown; query remote and permission evidence before retry" % op.get("id"))
        elif result["outcome"] == "partial_success":
            warnings.append("%s partial success; inspect actual state before continuing" % op.get("id"))
    blocking = counts["unknown"] > 0 or counts["partial_success"] > 0
    return {"operations": operations, "aggregate": counts, "blocking": blocking, "warnings": warnings}


def main(argv):
    if len(argv) < 2:
        print("usage: spike.py <config|capabilities|issue|writes> <fixture> [config]", file=sys.stderr)
        return 2
    command = argv[1]
    fixture = load_json(argv[2])
    if command == "config":
        result = validate_config(fixture)
    elif command == "capabilities":
        config = load_json(argv[3])
        result = capability_report(fixture, config)
    elif command == "issue":
        config = load_json(argv[3])
        result = normalize_issue(fixture, config)
    elif command == "writes":
        result = classify_writes(fixture)
    else:
        print("unknown command: %s" % command, file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
