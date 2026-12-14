"""Installation Manifest v1 validation and construction."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .errors import (
    INSTALL_INVENTORY_MISMATCH,
    INSTALL_MANIFEST_INVALID,
    INSTALL_METADATA_INVALID,
    INSTALL_METADATA_MISSING,
    INSTALL_SCHEMA_UNSUPPORTED,
    DevflowError,
)
from .installation_fs import safe_join
from .installation_contract import (
    DISTRIBUTION_PATH,
    INSTALL_SCHEMA,
    canonical_json_bytes,
    file_sha256,
    parse_json_bytes,
    read_json_file,
    role_for_path,
    schema_error,
    sha256_bytes,
    validate_commit,
    validate_digest,
    validate_file_records,
    validate_version,
)

TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def _metadata_record(distribution_raw: bytes) -> dict[str, Any]:
    return {
        "path": DISTRIBUTION_PATH,
        "role": "distribution_metadata",
        "sha256": sha256_bytes(distribution_raw),
        "size": len(distribution_raw),
    }


def manifest_from_distribution(distribution: dict[str, Any], installed_at: str) -> dict[str, Any]:
    version = validate_version(distribution["version"])
    source_commit = validate_commit(distribution["source_commit"])
    digest = validate_digest(distribution["distribution_sha256"])
    raw = canonical_json_bytes(distribution["inventory"])
    if sha256_bytes(raw) != digest:
        raise DevflowError(INSTALL_METADATA_INVALID, "distribution inventory is not canonical", {})
    records = list(distribution["files"]) + [_metadata_record(raw)]
    records.sort(key=lambda record: record["path"])
    return {
        "schema": INSTALL_SCHEMA,
        "kit": {
            "version": version,
            "source_commit": source_commit,
            "distribution_sha256": digest,
        },
        "installed_at": installed_at,
        "files": records,
    }


def validate_manifest(
    data: Any,
    *,
    inventory: dict[str, Any] | None = None,
    distribution_digest: str | None = None,
) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise DevflowError(INSTALL_MANIFEST_INVALID, "installation manifest must be an object", {})
    if data.get("schema") != INSTALL_SCHEMA:
        raise schema_error("installation manifest", data.get("schema"), INSTALL_SCHEMA)
    if set(data) != {"schema", "kit", "installed_at", "files"}:
        raise DevflowError(INSTALL_MANIFEST_INVALID, "installation manifest has an invalid shape", {"keys": sorted(data)})
    kit = data.get("kit")
    if not isinstance(kit, dict) or set(kit) != {"version", "source_commit", "distribution_sha256"}:
        raise DevflowError(INSTALL_MANIFEST_INVALID, "invalid kit object", {})
    version = validate_version(kit["version"])
    source_commit = validate_commit(kit["source_commit"])
    digest = validate_digest(kit["distribution_sha256"])
    installed_at = data.get("installed_at")
    if not isinstance(installed_at, str) or not TIMESTAMP_RE.match(installed_at):
        raise DevflowError(INSTALL_MANIFEST_INVALID, "installed_at is not UTC RFC 3339", {})
    records = validate_file_records(data["files"], include_distribution_metadata=True)
    metadata = [record for record in records if record["role"] == "distribution_metadata"]
    if len(metadata) != 1:
        raise DevflowError(INSTALL_MANIFEST_INVALID, "manifest must contain exactly one distribution metadata record", {})
    if metadata[0]["sha256"] != digest:
        raise DevflowError(INSTALL_MANIFEST_INVALID, "distribution metadata hash does not match kit digest", {})
    if distribution_digest is not None and digest != validate_digest(distribution_digest):
        raise DevflowError(INSTALL_INVENTORY_MISMATCH, "manifest digest does not match the selected distribution", {})
    if inventory is not None:
        if version != inventory["version"] or source_commit != inventory["source_commit"]:
            raise DevflowError(INSTALL_INVENTORY_MISMATCH, "manifest kit pin does not match the inventory", {})
        expected = {(record["path"], record["role"], record["sha256"], record["size"]) for record in inventory["files"]}
        actual = {
            (record["path"], record["role"], record["sha256"], record["size"])
            for record in records
            if record["role"] != "distribution_metadata"
        }
        if actual != expected:
            missing = sorted(expected - actual)
            extra = sorted(actual - expected)
            raise DevflowError(
                INSTALL_INVENTORY_MISMATCH,
                "manifest file records do not match the inventory",
                {"missing": missing[:20], "extra": extra[:20]},
            )
    return {
        "schema": INSTALL_SCHEMA,
        "kit": {"version": version, "source_commit": source_commit, "distribution_sha256": digest},
        "installed_at": installed_at,
        "files": records,
    }


def load_manifest(
    path: str | Path,
    *,
    inventory: dict[str, Any] | None = None,
    distribution_digest: str | None = None,
) -> dict[str, Any]:
    data = read_json_file(path, "installation manifest")
    return validate_manifest(data, inventory=inventory, distribution_digest=distribution_digest)


def manifest_bytes(manifest: dict[str, Any]) -> bytes:
    return canonical_json_bytes(manifest)


def verify_installed_files(root: str | Path, manifest: dict[str, Any]) -> list[dict[str, Any]]:
    project_root = Path(root)
    results: list[dict[str, Any]] = []
    for record in manifest["files"]:
        try:
            path = safe_join(project_root, record["path"])
        except DevflowError as exc:
            results.append({**record, "state": "unsafe_type", "error": getattr(exc, "code", "unsafe_path")})
            continue
        try:
            stat = path.lstat()
        except OSError:
            results.append({**record, "state": "missing"})
            continue
        if path.is_symlink():
            results.append({**record, "state": "unsafe_type"})
            continue
        if not path.is_file():
            results.append({**record, "state": "unsafe_type"})
            continue
        if stat.st_size != record["size"] or file_sha256(path) != record["sha256"]:
            results.append({**record, "state": "modified"})
            continue
        results.append({**record, "state": "verified"})
    return results


def find_manifest_path(project_root: str | Path) -> Path:
    return Path(project_root) / ".devflow" / "installation.json"


def read_manifest_if_present(
    project_root: str | Path,
    *,
    inventory: dict[str, Any] | None = None,
    distribution_digest: str | None = None,
) -> dict[str, Any] | None:
    path = find_manifest_path(project_root)
    if not path.exists():
        return None
    return load_manifest(path, inventory=inventory, distribution_digest=distribution_digest)
