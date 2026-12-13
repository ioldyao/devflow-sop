"""Task Manifest v1 validation.

This module performs deterministic, read-only validation. It never repairs,
rewrites, executes, or fetches data referenced by a manifest.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import PurePosixPath
from typing import Any

from .errors import (
    IDENTITY_MISMATCH,
    LIVE_STATE_DUPLICATION,
    MANIFEST_TOO_LARGE,
    PATH_INVALID,
    SCHEMA_INVALID,
    SCHEMA_UNSUPPORTED,
    SENSITIVE_CONTENT,
    SHA_INVALID,
    DevflowError,
)
from .redact import TOKEN_ASSIGN_RE, TOKEN_VALUE_RE, URL_USERINFO_RE

SCHEMA = "devflow.task-manifest/v1"
MAX_MANIFEST_BYTES = 64 * 1024
MAX_EXTENSIONS_BYTES = 8 * 1024
MAX_STRING_LENGTH = 4000
MAX_LIST_ITEMS = 20
MAX_DOCUMENTS = 8

TOP_LEVEL_KEYS = {
    "schema", "task", "owner", "checkpoint", "documents", "verification",
    "review", "recovery", "handoff", "extensions",
}
TASK_KEYS = {"repository_id", "repository_full_name", "issue_number", "issue_node_id"}
OWNER_KEYS = {"actor", "agent", "session", "claimed_at"}
CHECKPOINT_KEYS = {"branch", "base", "base_sha", "recorded_sha", "verified_at"}
DOCUMENT_KEYS = {"design", "spec", "plan", "evidence", "change_note"}
DOCUMENT_ENTRY_KEYS = {"path", "sha"}
VERIFICATION_KEYS = {"sha", "status", "command", "exit_code", "recorded_at", "path"}
REVIEW_KEYS = {"sha", "verdict", "independence", "role", "recorded_at", "path"}
RECOVERY_KEYS = {"completed", "remaining", "blockers", "next"}
HANDOFF_KEYS = {
    "from_actor", "from_agent", "from_session", "to_actor", "to_agent",
    "to_session", "state", "requested_at", "resolved_at", "note",
    "branch", "checkpoint_sha",
}
HANDOFF_STATES = {
    "offered", "accept_pending_persistence", "persisted", "rejected",
    "cancelled", "superseded",
}
VERIFICATION_STATES = {"passed", "failed", "skipped", "unexecuted", "not_verified"}
REVIEW_VERDICTS = {"ready", "needs fixes", "incomplete", "blocked", "pending review"}

LIVE_STATE_KEYS = {
    "status", "state", "state_reason", "lifecycle", "type", "risk", "labels",
    "dependencies", "blocked_by", "blocking", "sub_issues", "milestone",
    "pull_request", "pull_requests", "pr", "prs", "checks", "ci", "board",
    "board_status", "project_status",
}
SHA_RE = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")
NODE_ID_RE = re.compile(r"^[A-Za-z0-9_=-]{3,256}$")
LOGIN_RE = re.compile(r"^[A-Za-z0-9-]{1,39}$")
FULL_NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
BRANCH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,240}$")
TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
FORBIDDEN_PATH_PARTS = {".git", ".ssh", ".aws", ".config", "credentials"}
SENSITIVE_PATTERNS = (
    TOKEN_ASSIGN_RE,
    TOKEN_VALUE_RE,
    URL_USERINFO_RE,
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----", re.IGNORECASE),
)


class DuplicateKeyError(ValueError):
    def __init__(self, key: str):
        super().__init__(key)
        self.key = key


def _object_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateKeyError(key)
        result[key] = value
    return result


def _error(code: str, message: str, detail: dict[str, Any] | None = None) -> DevflowError:
    return DevflowError(code, message, detail or {})


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _validate_timestamp(value: Any, path: str) -> None:
    if not isinstance(value, str) or not TIMESTAMP_RE.fullmatch(value):
        raise _error(SCHEMA_INVALID, "timestamp must be UTC YYYY-MM-DDTHH:MM:SSZ", {"field": path})
    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as exc:
        raise _error(SCHEMA_INVALID, "timestamp is not a real UTC date", {"field": path}) from exc
    if parsed.strftime("%Y-%m-%dT%H:%M:%SZ") != value:
        raise _error(SCHEMA_INVALID, "timestamp is not canonical UTC", {"field": path})


def validate_sha(value: Any, field: str) -> str:
    if not isinstance(value, str) or not SHA_RE.fullmatch(value):
        raise _error(SHA_INVALID, "full lowercase Git object ID required", {"field": field})
    return value


def validate_repo_path(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value or len(value) > 1024:
        raise _error(PATH_INVALID, "repo-relative POSIX path required", {"field": field})
    if "\x00" in value or any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise _error(PATH_INVALID, "path contains a control character", {"field": field})
    if "\\" in value or value.startswith(("/", "~")) or re.match(r"^[A-Za-z]:", value):
        raise _error(PATH_INVALID, "absolute or non-POSIX path is forbidden", {"field": field})
    parts = value.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise _error(PATH_INVALID, "empty, dot, or traversal path segment is forbidden", {"field": field})
    if any(part.casefold() in FORBIDDEN_PATH_PARTS for part in parts):
        raise _error(PATH_INVALID, "sensitive or Git-internal path is forbidden", {"field": field})
    if PurePosixPath(value).is_absolute():
        raise _error(PATH_INVALID, "absolute path is forbidden", {"field": field})
    return value


def _reject_duplicate_json_keys(raw: str) -> Any:
    try:
        return json.loads(raw, object_pairs_hook=_object_pairs)
    except DuplicateKeyError as exc:
        raise _error(SCHEMA_INVALID, "duplicate JSON object key", {"key": exc.key}) from exc
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise _error(SCHEMA_INVALID, "manifest is not valid UTF-8 JSON", {"position": getattr(exc, "pos", None)}) from exc


def _scan_sensitive(value: Any, field: str = "manifest") -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            _scan_sensitive(str(key), "%s.<key>" % field)
            _scan_sensitive(item, "%s.%s" % (field, key))
        return
    if isinstance(value, list):
        for index, item in enumerate(value):
            _scan_sensitive(item, "%s[%d]" % (field, index))
        return
    if isinstance(value, str):
        for pattern in SENSITIVE_PATTERNS:
            if pattern.search(value):
                raise _error(SENSITIVE_CONTENT, "sensitive content pattern detected", {"field": field})
        if len(value) > MAX_STRING_LENGTH and not field.endswith(".note"):
            raise _error(SCHEMA_INVALID, "string exceeds maximum length", {"field": field, "max": MAX_STRING_LENGTH})
        return
    if isinstance(value, float):
        if not (value == value and abs(value) != float("inf")):
            raise _error(SCHEMA_INVALID, "manifest contains a non-finite number", {"field": field})
        return
    if value is None or isinstance(value, (bool, int)):
        return
    raise _error(SCHEMA_INVALID, "manifest contains a non-JSON value", {"field": field})


def _check_keys(value: dict[str, Any], allowed: set[str], field: str, *, allow_unknown: bool = False) -> list[str]:
    unknown = sorted(set(value) - allowed)
    reserved = sorted(key for key in unknown if key.casefold() in LIVE_STATE_KEYS)
    if reserved:
        raise _error(LIVE_STATE_DUPLICATION, "manifest contains live tracker state", {"field": field, "keys": reserved})
    if unknown and not allow_unknown:
        raise _error(SCHEMA_INVALID, "unknown field in recognized object", {"field": field, "keys": unknown})
    return unknown


def _reject_live_state_keys(value: Any, field: str) -> None:
    if isinstance(value, dict):
        reserved = sorted(key for key in value if str(key).casefold() in LIVE_STATE_KEYS)
        if reserved:
            raise _error(LIVE_STATE_DUPLICATION, "extensions contain live tracker state", {"field": field, "keys": reserved})
        for key, item in value.items():
            _reject_live_state_keys(item, "%s.%s" % (field, key))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _reject_live_state_keys(item, "%s[%d]" % (field, index))


def _validate_string(value: Any, field: str, *, nonempty: bool = True, max_length: int = MAX_STRING_LENGTH) -> str:
    if not isinstance(value, str) or (nonempty and not value.strip()) or len(value) > max_length:
        raise _error(SCHEMA_INVALID, "invalid string field", {"field": field, "max_length": max_length})
    return value


def _validate_list(value: Any, field: str) -> list[str]:
    if not isinstance(value, list) or len(value) > MAX_LIST_ITEMS:
        raise _error(SCHEMA_INVALID, "expected bounded string array", {"field": field, "max_items": MAX_LIST_ITEMS})
    result = []
    for index, item in enumerate(value):
        result.append(_validate_string(item, "%s[%d]" % (field, index), max_length=1000))
    return result


def _validate_identity(manifest: dict[str, Any], expected: dict[str, Any] | None) -> dict[str, bool]:
    task = manifest["task"]
    if expected is None:
        return {"repository_match": False, "issue_match": False}
    repo_match = str(task["repository_id"]) == str(expected.get("repository_id"))
    number_match = task["issue_number"] == expected.get("issue_number")
    node_match = str(task["issue_node_id"]) == str(expected.get("issue_node_id"))
    full_name_match = str(task["repository_full_name"]).casefold() == str(expected.get("repository_full_name", "")).casefold()
    if not repo_match or not number_match or not node_match or not full_name_match:
        raise _error(
            IDENTITY_MISMATCH,
            "manifest identity does not match the live task",
            {"repository_match": repo_match, "issue_number_match": number_match, "issue_node_id_match": node_match, "full_name_match": full_name_match},
        )
    return {"repository_match": True, "issue_match": True}


def _canonical_node_id(value: Any, field: str) -> str:
    """Validate GitHub node IDs without accepting numeric database IDs."""
    if not isinstance(value, str) or not NODE_ID_RE.fullmatch(value):
        raise _error(SCHEMA_INVALID, "invalid GitHub node ID", {"field": field})
    return value


def validate_manifest_data(
    data: Any,
    *,
    expected_identity: dict[str, Any] | None = None,
    raw_bytes: int | None = None,
) -> dict[str, Any]:
    if raw_bytes is not None and raw_bytes > MAX_MANIFEST_BYTES:
        raise _error(MANIFEST_TOO_LARGE, "manifest exceeds maximum size", {"size": raw_bytes, "max": MAX_MANIFEST_BYTES})
    if not isinstance(data, dict):
        raise _error(SCHEMA_INVALID, "manifest root must be an object")

    unknown_top = _check_keys(data, TOP_LEVEL_KEYS, "manifest", allow_unknown=True)
    extensions = data.get("extensions", {})
    if not isinstance(extensions, dict):
        raise _error(SCHEMA_INVALID, "extensions must be an object", {"field": "extensions"})
    _reject_live_state_keys(extensions, "extensions")
    extensions_bytes = len(json.dumps(extensions, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    if extensions_bytes > MAX_EXTENSIONS_BYTES:
        raise _error(MANIFEST_TOO_LARGE, "extensions exceeds maximum size", {"size": extensions_bytes, "max": MAX_EXTENSIONS_BYTES})
    if data.get("schema") != SCHEMA:
        raise _error(SCHEMA_UNSUPPORTED, "unsupported Task Manifest schema", {"schema": data.get("schema")})

    for key in sorted(unknown_top):
        if key.casefold() in LIVE_STATE_KEYS:
            raise _error(LIVE_STATE_DUPLICATION, "manifest contains live tracker state", {"keys": [key]})

    required_objects = {
        "task": (TASK_KEYS, {"repository_id", "repository_full_name", "issue_number", "issue_node_id"}),
        "owner": (OWNER_KEYS, {"actor", "claimed_at"}),
        "checkpoint": (CHECKPOINT_KEYS, {"branch", "base", "recorded_sha", "verified_at"}),
    }
    for name, (allowed, required) in required_objects.items():
        obj = data.get(name)
        if not isinstance(obj, dict):
            raise _error(SCHEMA_INVALID, "required object missing or invalid", {"field": name})
        _check_keys(obj, allowed, name)
        missing = sorted(required - set(obj))
        if missing:
            raise _error(SCHEMA_INVALID, "required object fields missing", {"field": name, "missing": missing})

    task = data["task"]
    _canonical_node_id(task["repository_id"], "task.repository_id")
    _validate_string(task["repository_full_name"], "task.repository_full_name", max_length=256)
    if not FULL_NAME_RE.fullmatch(task["repository_full_name"]):
        raise _error(SCHEMA_INVALID, "repository full name must be owner/repo", {"field": "task.repository_full_name"})
    if not _is_int(task["issue_number"]) or task["issue_number"] <= 0:
        raise _error(SCHEMA_INVALID, "issue number must be a positive integer", {"field": "task.issue_number"})
    _canonical_node_id(task["issue_node_id"], "task.issue_node_id")

    owner = data["owner"]
    actor = _validate_string(owner["actor"], "owner.actor", max_length=39)
    if not LOGIN_RE.fullmatch(actor):
        raise _error(SCHEMA_INVALID, "invalid GitHub login", {"field": "owner.actor"})
    _validate_timestamp(owner["claimed_at"], "owner.claimed_at")
    if "agent" in owner:
        _validate_string(owner["agent"], "owner.agent", max_length=256)
    if "session" in owner:
        _validate_string(owner["session"], "owner.session", max_length=256)

    checkpoint = data["checkpoint"]
    branch = _validate_string(checkpoint["branch"], "checkpoint.branch", max_length=241)
    if not BRANCH_RE.fullmatch(branch) or ".." in branch or branch.endswith(("/", ".", ".lock")) or "//" in branch:
        raise _error(SCHEMA_INVALID, "invalid task branch name", {"field": "checkpoint.branch"})
    base = _validate_string(checkpoint["base"], "checkpoint.base", max_length=241)
    if not BRANCH_RE.fullmatch(base):
        raise _error(SCHEMA_INVALID, "invalid base branch name", {"field": "checkpoint.base"})
    validate_sha(checkpoint["recorded_sha"], "checkpoint.recorded_sha")
    _validate_timestamp(checkpoint["verified_at"], "checkpoint.verified_at")
    if "base_sha" in checkpoint:
        validate_sha(checkpoint["base_sha"], "checkpoint.base_sha")

    docs = data.get("documents", {})
    if not isinstance(docs, dict):
        raise _error(SCHEMA_INVALID, "documents must be an object", {"field": "documents"})
    if "documents" in data and not docs:
        raise _error(SCHEMA_INVALID, "documents must not be empty when present", {"field": "documents"})
    if set(docs) - DOCUMENT_KEYS:
        raise _error(SCHEMA_INVALID, "unknown document kind", {"field": "documents", "keys": sorted(set(docs) - DOCUMENT_KEYS)})
    if len(docs) > MAX_DOCUMENTS:
        raise _error(SCHEMA_INVALID, "too many document references", {"field": "documents", "max": MAX_DOCUMENTS})
    for name, entry in docs.items():
        if not isinstance(entry, dict):
            raise _error(SCHEMA_INVALID, "document reference must be an object", {"field": "documents.%s" % name})
        _check_keys(entry, DOCUMENT_ENTRY_KEYS, "documents.%s" % name)
        if set(entry) != DOCUMENT_ENTRY_KEYS:
            raise _error(SCHEMA_INVALID, "document path and sha are required", {"field": "documents.%s" % name})
        validate_repo_path(entry["path"], "documents.%s.path" % name)
        validate_sha(entry["sha"], "documents.%s.sha" % name)

    verification = data.get("verification")
    if verification is not None:
        if not isinstance(verification, dict):
            raise _error(SCHEMA_INVALID, "verification must be an object", {"field": "verification"})
        _check_keys(verification, VERIFICATION_KEYS, "verification")
        for key in ("sha", "status", "recorded_at"):
            if key not in verification:
                raise _error(SCHEMA_INVALID, "verification field missing", {"field": "verification.%s" % key})
        validate_sha(verification["sha"], "verification.sha")
        if verification["status"] not in VERIFICATION_STATES:
            raise _error(SCHEMA_INVALID, "invalid verification status", {"field": "verification.status"})
        if "command" in verification:
            _validate_string(verification["command"], "verification.command", max_length=1000)
        if "exit_code" in verification and not _is_int(verification["exit_code"]):
            raise _error(SCHEMA_INVALID, "exit_code must be an integer", {"field": "verification.exit_code"})
        _validate_timestamp(verification["recorded_at"], "verification.recorded_at")
        if "path" in verification:
            validate_repo_path(verification["path"], "verification.path")

    review = data.get("review")
    if review is not None:
        if not isinstance(review, dict):
            raise _error(SCHEMA_INVALID, "review must be an object", {"field": "review"})
        _check_keys(review, REVIEW_KEYS, "review")
        for key in ("sha", "verdict", "independence", "role", "recorded_at"):
            if key not in review:
                raise _error(SCHEMA_INVALID, "review field missing", {"field": "review.%s" % key})
        validate_sha(review["sha"], "review.sha")
        if review["verdict"] not in REVIEW_VERDICTS:
            raise _error(SCHEMA_INVALID, "invalid review verdict", {"field": "review.verdict"})
        for key in ("independence", "role"):
            _validate_string(review[key], "review.%s" % key, max_length=256)
        _validate_timestamp(review["recorded_at"], "review.recorded_at")
        if "path" in review:
            validate_repo_path(review["path"], "review.path")

    recovery = data.get("recovery")
    recovery_state = "absent"
    recovery_missing: list[str] = []
    if recovery is not None:
        if not isinstance(recovery, dict):
            raise _error(SCHEMA_INVALID, "recovery must be an object", {"field": "recovery"})
        _check_keys(recovery, RECOVERY_KEYS, "recovery")
        missing = sorted(RECOVERY_KEYS - set(recovery))
        if missing:
            recovery_state = "incomplete"
            recovery_missing = missing
        else:
            for key in ("completed", "remaining", "blockers"):
                _validate_list(recovery[key], "recovery.%s" % key)
            _validate_string(recovery["next"], "recovery.next", max_length=1000)
            recovery_state = "complete"

    handoff = data.get("handoff")
    if handoff is not None:
        if not isinstance(handoff, dict):
            raise _error(SCHEMA_INVALID, "handoff must be an object", {"field": "handoff"})
        _check_keys(handoff, HANDOFF_KEYS, "handoff")
        for required in ("from_actor", "to_actor", "state", "requested_at"):
            if required not in handoff:
                raise _error(SCHEMA_INVALID, "handoff field missing", {"field": "handoff.%s" % required})
        if handoff["state"] not in HANDOFF_STATES:
            raise _error(SCHEMA_INVALID, "invalid handoff state", {"field": "handoff.state"})
        for key in ("from_actor", "to_actor"):
            actor_value = _validate_string(handoff[key], "handoff.%s" % key, max_length=39)
            if not LOGIN_RE.fullmatch(actor_value):
                raise _error(SCHEMA_INVALID, "invalid handoff actor", {"field": "handoff.%s" % key})
        for key in ("from_agent", "from_session", "to_agent", "to_session", "note"):
            if key in handoff:
                _validate_string(handoff[key], "handoff.%s" % key, max_length=1000)
        _validate_timestamp(handoff["requested_at"], "handoff.requested_at")
        if "resolved_at" in handoff:
            _validate_timestamp(handoff["resolved_at"], "handoff.resolved_at")
        if "branch" in handoff:
            handoff_branch = _validate_string(handoff["branch"], "handoff.branch", max_length=241)
            if not BRANCH_RE.fullmatch(handoff_branch) or ".." in handoff_branch:
                raise _error(SCHEMA_INVALID, "invalid handoff branch", {"field": "handoff.branch"})
        if "checkpoint_sha" in handoff:
            validate_sha(handoff["checkpoint_sha"], "handoff.checkpoint_sha")

    _scan_sensitive(data)
    identity = _validate_identity(data, expected_identity)
    return {
        "ok": True,
        "schema": SCHEMA,
        "identity": identity,
        "unknown_fields": unknown_top,
        "warnings": ["unknown top-level fields preserved but not interpreted"] if unknown_top else [],
        "errors": [],
        "recovery_state": recovery_state,
        "recovery_missing": recovery_missing,
        "size_bytes": raw_bytes if raw_bytes is not None else len(json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode("utf-8")),
    }


def validate_manifest_text(
    raw: bytes | str,
    *,
    expected_identity: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    if isinstance(raw, bytes):
        raw_bytes = len(raw)
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise _error(SCHEMA_INVALID, "manifest must be UTF-8", {"start": exc.start}) from exc
    elif isinstance(raw, str):
        text = raw
        raw_bytes = len(raw.encode("utf-8"))
    else:
        raise _error(SCHEMA_INVALID, "manifest input must be text or bytes")
    if raw_bytes > MAX_MANIFEST_BYTES:
        raise _error(MANIFEST_TOO_LARGE, "manifest exceeds maximum size", {"size": raw_bytes, "max": MAX_MANIFEST_BYTES})
    try:
        data = _reject_duplicate_json_keys(text)
        report = validate_manifest_data(data, expected_identity=expected_identity, raw_bytes=raw_bytes)
    except RecursionError as exc:
        raise _error(SCHEMA_INVALID, "manifest nesting is too deep", {"reason": "nesting_too_deep"}) from exc
    return data, report
