"""Shared contracts for installation and distribution documents.

This module is pure and read-only: path policy, strict JSON, canonical bytes,
digests, and stable schema/role constants. It performs no filesystem mutation.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from .errors import (
    INSTALL_MANIFEST_INVALID,
    INSTALL_METADATA_INVALID,
    INSTALL_METADATA_MISSING,
    INSTALL_PATH_UNSAFE,
    INSTALL_SCHEMA_UNSUPPORTED,
    DevflowError,
)

INSTALL_SCHEMA = "devflow.installation/v1"
DISTRIBUTION_SCHEMA = "devflow.distribution/v1"
JOURNAL_SCHEMA = "devflow.installation-journal/v1"
METADATA_SCHEMA = "devflow.distribution-metadata/v1"

INSTALL_MANIFEST_PATH = ".devflow/installation.json"
JOURNAL_PATH = ".devflow/installation.pending.json"
DISTRIBUTION_PATH = ".devflow/distribution.json"
METADATA_PATH = ".devflow/METADATA.json"
LICENSE_PATH = ".devflow/LICENSE"
NOTICE_PATH = ".devflow/THIRD_PARTY_NOTICES.md"
LAUNCHER_PATH = ".devflow/bin/devflow.py"

ALL_ROLES = {
    "launcher",
    "tool",
    "distribution_metadata",
    "portable_skill",
    "shared_reference",
    "license",
    "notice",
    "metadata",
}
INVENTORY_ROLES = ALL_ROLES - {"distribution_metadata"}
REQUIRED_SKILLS = (
    "devflow-status",
    "devflow-task",
    "devflow-design-plan",
    "devflow-implement",
    "devflow-review",
    "devflow-deliver",
    "devflow-checkpoint-resume",
)
VERSION_RE = re.compile(r"^[0-9A-Za-z][0-9A-Za-z._+-]{0,63}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
DRIVE_RE = re.compile(r"^[A-Za-z]:")
CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")

MAX_DOCUMENT_BYTES = 64 * 1024
MAX_FILES = 2000
MAX_AGGREGATE_SIZE = 16 * 1024 * 1024
MAX_PATH_LENGTH = 512


class DuplicateKeyError(ValueError):
    def __init__(self, key: str):
        super().__init__("duplicate JSON field: %s" % key)
        self.key = key


def _no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateKeyError(key)
        result[key] = value
    return result


def _reject_constant(value: str) -> Any:
    raise ValueError("non-finite JSON number: %s" % value)


def parse_json_bytes(raw: bytes, label: str, max_bytes: int = MAX_DOCUMENT_BYTES) -> Any:
    if len(raw) > max_bytes:
        raise DevflowError(INSTALL_MANIFEST_INVALID, "%s is too large" % label, {"max_bytes": max_bytes})
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise DevflowError(INSTALL_MANIFEST_INVALID, "%s is not UTF-8" % label, {}) from exc
    try:
        return json.loads(text, object_pairs_hook=_no_duplicates, parse_constant=_reject_constant)
    except (json.JSONDecodeError, DuplicateKeyError, ValueError) as exc:
        raise DevflowError(INSTALL_MANIFEST_INVALID, "%s is not strict JSON" % label, {"reason": str(exc)}) from exc


def read_json_file(path: str | Path, label: str, max_bytes: int = MAX_DOCUMENT_BYTES) -> Any:
    try:
        raw = Path(path).read_bytes()
    except OSError as exc:
        raise DevflowError(INSTALL_MANIFEST_INVALID, "%s cannot be read" % label, {"path": str(path)}) from exc
    return parse_json_bytes(raw, label, max_bytes=max_bytes)


def canonical_json_bytes(value: Any) -> bytes:
    return (
        json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n"
    ).encode("utf-8")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def file_sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_version(value: Any) -> str:
    if not isinstance(value, str) or not VERSION_RE.match(value):
        raise DevflowError(INSTALL_MANIFEST_INVALID, "invalid release version", {"version": value})
    return value


def validate_commit(value: Any) -> str:
    if not isinstance(value, str) or not COMMIT_RE.match(value):
        raise DevflowError(INSTALL_MANIFEST_INVALID, "invalid source commit", {"source_commit": value})
    return value


def validate_digest(value: Any) -> str:
    if not isinstance(value, str) or not SHA256_RE.match(value):
        raise DevflowError(INSTALL_MANIFEST_INVALID, "invalid SHA-256 digest", {})
    return value


def validate_size(value: Any) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise DevflowError(INSTALL_MANIFEST_INVALID, "invalid file size", {"size": value})
    return value


def role_for_path(path: str) -> str | None:
    if path == LAUNCHER_PATH:
        return "launcher"
    if path == DISTRIBUTION_PATH:
        return "distribution_metadata"
    if path == LICENSE_PATH:
        return "license"
    if path == NOTICE_PATH:
        return "notice"
    if path == METADATA_PATH:
        return "metadata"
    if path.startswith(".devflow/kit/devflow/") and path.endswith(".py"):
        return "tool"
    if path.startswith(".claude/skills/devflow-") and path.endswith(".md"):
        return "portable_skill"
    if path.startswith(".claude/skills/_shared/references/") and path.endswith(".md"):
        return "shared_reference"
    return None


def _validate_path_components(path: Any) -> str:
    if not isinstance(path, str) or not path:
        raise DevflowError(INSTALL_PATH_UNSAFE, "path must be a non-empty string", {})
    if len(path) > MAX_PATH_LENGTH:
        raise DevflowError(INSTALL_PATH_UNSAFE, "path is too long", {"path": path})
    if path.startswith("/") or path.startswith("\\") or DRIVE_RE.match(path):
        raise DevflowError(INSTALL_PATH_UNSAFE, "absolute or drive path is not allowed", {"path": path})
    if "\\" in path or CONTROL_RE.search(path):
        raise DevflowError(INSTALL_PATH_UNSAFE, "unsafe path characters", {"path": path})
    for part in path.split("/"):
        if part in {"", ".", ".."}:
            raise DevflowError(INSTALL_PATH_UNSAFE, "empty/dot path component", {"path": path})
        if part.endswith((".", " ")):
            raise DevflowError(INSTALL_PATH_UNSAFE, "path component ends with dot or space", {"path": path})
        if part.lower() == ".git":
            raise DevflowError(INSTALL_PATH_UNSAFE, "Git metadata path is not allowed", {"path": path})
    return path


def validate_rel_path(path: Any, role: str | None = None) -> str:
    _validate_path_components(path)
    observed = role_for_path(path)
    if observed is None:
        raise DevflowError(INSTALL_PATH_UNSAFE, "path is outside the installation allowlist", {"path": path})
    if role is not None and role != observed:
        raise DevflowError(
            INSTALL_PATH_UNSAFE,
            "role does not match path",
            {"path": path, "role": role, "expected_role": observed},
        )
    if any(part == "__pycache__" or part.startswith(".") for part in path.split("/")[2:]):
        raise DevflowError(INSTALL_PATH_UNSAFE, "payload path contains a cache or hidden component", {"path": path})
    return path


def validate_metadata_rel_path(path: Any) -> str:
    if path not in {INSTALL_MANIFEST_PATH, JOURNAL_PATH, DISTRIBUTION_PATH}:
        raise DevflowError(INSTALL_PATH_UNSAFE, "path is not an approved installation metadata path", {"path": path})
    return _validate_path_components(path)


def validate_config_rel_path(path: Any) -> str:
    if not isinstance(path, str) or not path:
        raise DevflowError(INSTALL_PATH_UNSAFE, "config path must be a non-empty string", {})
    if len(path) > MAX_PATH_LENGTH:
        raise DevflowError(INSTALL_PATH_UNSAFE, "config path is too long", {"path": path})
    if path.startswith("/") or path.startswith("\\") or DRIVE_RE.match(path):
        raise DevflowError(INSTALL_PATH_UNSAFE, "config path must be relative", {"path": path})
    if "\\" in path or CONTROL_RE.search(path):
        raise DevflowError(INSTALL_PATH_UNSAFE, "unsafe config path characters", {"path": path})
    for part in path.split("/"):
        if part in {"", ".", ".."} or part.endswith((".", " ")) or part.lower() == ".git":
            raise DevflowError(INSTALL_PATH_UNSAFE, "unsafe config path component", {"path": path})
    if not path.startswith(".devflow/") or not path.endswith(".json"):
        raise DevflowError(INSTALL_PATH_UNSAFE, "config path must be under .devflow and end with .json", {"path": path})
    if path in {INSTALL_MANIFEST_PATH, JOURNAL_PATH, DISTRIBUTION_PATH}:
        raise DevflowError(INSTALL_PATH_UNSAFE, "config path overlaps installation metadata", {"path": path})
    return path


def path_key(path: str) -> str:
    return path.casefold()


def validate_file_records(records: Any, *, include_distribution_metadata: bool) -> list[dict[str, Any]]:
    if not isinstance(records, list) or not records:
        raise DevflowError(INSTALL_MANIFEST_INVALID, "files must be a non-empty array", {})
    if len(records) > MAX_FILES:
        raise DevflowError(INSTALL_MANIFEST_INVALID, "too many file records", {"count": len(records)})
    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    total = 0
    previous: str | None = None
    for index, record in enumerate(records):
        if not isinstance(record, dict) or set(record) != {"path", "role", "sha256", "size"}:
            raise DevflowError(INSTALL_MANIFEST_INVALID, "invalid file record shape", {"index": index})
        path = validate_rel_path(record["path"], None)
        role = record["role"]
        if not isinstance(role, str) or role not in ALL_ROLES:
            raise DevflowError(INSTALL_MANIFEST_INVALID, "invalid file role", {"path": path, "role": role})
        if role == "distribution_metadata" and not include_distribution_metadata:
            raise DevflowError(INSTALL_MANIFEST_INVALID, "distribution metadata is not an inventory row", {"path": path})
        if role != "distribution_metadata" and role not in INVENTORY_ROLES:
            raise DevflowError(INSTALL_MANIFEST_INVALID, "invalid inventory role", {"path": path, "role": role})
        if role_for_path(path) != role:
            raise DevflowError(INSTALL_PATH_UNSAFE, "role/path mismatch", {"path": path, "role": role})
        key = path_key(path)
        if key in seen:
            raise DevflowError(INSTALL_MANIFEST_INVALID, "duplicate or case-colliding path", {"path": path})
        seen.add(key)
        if previous is not None and path < previous:
            raise DevflowError(INSTALL_MANIFEST_INVALID, "file records are not sorted by path", {"path": path})
        previous = path
        digest = validate_digest(record["sha256"])
        size = validate_size(record["size"])
        total += size
        if total > MAX_AGGREGATE_SIZE:
            raise DevflowError(INSTALL_MANIFEST_INVALID, "aggregate declared size is too large", {})
        result.append({"path": path, "role": role, "sha256": digest, "size": size})
    return result


def validate_required_distribution(files: list[dict[str, Any]]) -> None:
    roles = {record["role"] for record in files}
    for role in ("launcher", "tool", "license", "notice", "metadata"):
        if role not in roles:
            code = INSTALL_METADATA_MISSING if role in {"license", "notice", "metadata"} else INSTALL_METADATA_INVALID
            raise DevflowError(code, "distribution is missing required role", {"role": role})
    skill_names = {
        record["path"].split("/")[2]
        for record in files
        if record["role"] == "portable_skill"
    }
    missing = [name for name in REQUIRED_SKILLS if name not in skill_names]
    if missing:
        raise DevflowError(INSTALL_METADATA_INVALID, "distribution is missing required Skills", {"missing": missing})
    if not any(record["role"] == "shared_reference" for record in files):
        raise DevflowError(INSTALL_METADATA_MISSING, "distribution has no shared references", {})
    for name in REQUIRED_SKILLS:
        if not any(
            record["path"] == ".claude/skills/%s/SKILL.md" % name
            for record in files
        ):
            raise DevflowError(INSTALL_METADATA_INVALID, "Skill has no SKILL.md", {"skill": name})


def schema_error(label: str, schema: Any, expected: str) -> DevflowError:
    return DevflowError(
        INSTALL_SCHEMA_UNSUPPORTED,
        "%s has an unsupported schema" % label,
        {"schema": schema, "expected": expected},
    )


def now_utc() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")
