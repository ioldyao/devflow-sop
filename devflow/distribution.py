"""Deterministic distribution inventory build and verification.

The canonical source is copied into an installable distribution directory. The
inventory is written last and never lists itself; its digest is external.
"""

from __future__ import annotations

import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

from .errors import (
    INSTALL_CONFLICT,
    INSTALL_INVENTORY_MISMATCH,
    INSTALL_MANIFEST_INVALID,
    INSTALL_METADATA_INVALID,
    INSTALL_METADATA_MISSING,
    INSTALL_PATH_UNSAFE,
    INSTALL_SOURCE_UNVERIFIED,
    DevflowError,
)
from .installation_contract import (
    DISTRIBUTION_PATH,
    DISTRIBUTION_SCHEMA,
    LICENSE_PATH,
    METADATA_PATH,
    METADATA_SCHEMA,
    NOTICE_PATH,
    REQUIRED_SKILLS,
    canonical_json_bytes,
    file_sha256,
    parse_json_bytes,
    role_for_path,
    schema_error,
    sha256_bytes,
    validate_commit,
    validate_file_records,
    validate_rel_path,
    validate_required_distribution,
    validate_version,
)

SECRET_PATTERNS = (
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC |PGP )?PRIVATE KEY-----"),
)


def _reject_secret_content(path: Path, relative: str) -> None:
    if path.suffix.lower() not in {".py", ".md", ".json", ".txt", ""}:
        return
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError as exc:
        raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "distribution file is unreadable", {"path": relative}) from exc
    for pattern in SECRET_PATTERNS:
        if pattern.search(text):
            raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "distribution contains secret-like content", {"path": relative})



def _launcher_source(root: Path) -> str:
    source = root / "devflow" / "bin_launcher.py"
    if not source.is_file() or source.is_symlink():
        raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "launcher source is missing", {"path": str(source)})
    return source.read_text(encoding="utf-8")


def _metadata(version: str, source_commit: str) -> dict[str, Any]:
    return {
        "schema": METADATA_SCHEMA,
        "kit_version": version,
        "source_commit": source_commit,
        "license": "MIT",
    }


def _copy_payload(root: Path, output: Path, version: str, source_commit: str) -> None:
    devflow_source = root / "devflow"
    skills_source = root / "skills"
    license_source = root / "LICENSE"
    notice_source = root / "THIRD_PARTY_NOTICES.md"
    if not license_source.is_file() or license_source.is_symlink():
        raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "source is missing LICENSE", {})
    if not notice_source.is_file() or notice_source.is_symlink():
        raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "source is missing THIRD_PARTY_NOTICES.md", {})
    for required in (devflow_source, skills_source):
        if not required.is_dir() or required.is_symlink():
            raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "source root is missing a required directory", {"path": str(required)})

    launcher = output / ".devflow" / "bin" / "devflow.py"
    launcher.parent.mkdir(parents=True)
    launcher.write_text(_launcher_source(root), encoding="utf-8")

    kit = output / ".devflow" / "kit" / "devflow"
    kit.mkdir(parents=True)
    for source in sorted(devflow_source.glob("*.py")):
        if source.is_symlink() or not source.is_file():
            raise DevflowError(INSTALL_PATH_UNSAFE, "source package contains a non-regular file", {"path": str(source)})
        shutil.copyfile(source, kit / source.name)

    for skill in REQUIRED_SKILLS:
        source = skills_source / skill
        if not source.is_dir() or source.is_symlink():
            raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "source is missing a required Skill", {"skill": skill})
        destination = output / ".claude" / "skills" / skill
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(source, destination, symlinks=False)
    shared = skills_source / "_shared" / "references"
    if not shared.is_dir() or shared.is_symlink():
        raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "source is missing shared references", {})
    shutil.copytree(shared, output / ".claude" / "skills" / "_shared" / "references", symlinks=False)

    (output / ".devflow").mkdir(exist_ok=True)
    shutil.copyfile(license_source, output / LICENSE_PATH)
    shutil.copyfile(notice_source, output / NOTICE_PATH)
    (output / METADATA_PATH).write_bytes(canonical_json_bytes(_metadata(version, source_commit)))


def _walk_payload(root: Path) -> list[Path]:
    paths: list[Path] = []
    for current, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in dirnames:
            candidate = Path(current) / name
            if candidate.is_symlink():
                raise DevflowError(INSTALL_PATH_UNSAFE, "distribution contains a symlink", {"path": str(candidate)})
        for name in sorted(filenames):
            candidate = Path(current) / name
            if candidate.is_symlink():
                raise DevflowError(INSTALL_PATH_UNSAFE, "distribution contains a symlink", {"path": str(candidate)})
            if not candidate.is_file():
                raise DevflowError(INSTALL_PATH_UNSAFE, "distribution contains a non-regular file", {"path": str(candidate)})
            paths.append(candidate)
    return paths


def _inventory_from_output(root: Path, version: str, source_commit: str) -> dict[str, Any]:
    records: list[dict[str, Any]] = []
    for path in _walk_payload(root):
        rel = path.relative_to(root).as_posix()
        if rel == DISTRIBUTION_PATH:
            continue
        role = role_for_path(rel)
        if role is None or role == "distribution_metadata":
            raise DevflowError(INSTALL_PATH_UNSAFE, "distribution contains an unexpected path", {"path": rel})
        validate_rel_path(rel, role)
        _reject_secret_content(path, rel)
        records.append(
            {
                "path": rel,
                "role": role,
                "sha256": file_sha256(path),
                "size": path.stat().st_size,
            }
        )
    records.sort(key=lambda record: record["path"])
    validate_required_distribution(records)
    return {
        "schema": DISTRIBUTION_SCHEMA,
        "version": version,
        "source_commit": source_commit,
        "license": "MIT",
        "files": records,
    }


def build_distribution(
    root: str | Path,
    output: str | Path,
    version: str,
    source_commit: str,
    *,
    allow_dirty: bool = False,
) -> dict[str, Any]:
    source_root = Path(root).resolve()
    destination = Path(output)
    if destination.exists():
        raise DevflowError(INSTALL_CONFLICT, "distribution output already exists", {"path": str(destination)})
    version = validate_version(version)
    source_commit = validate_commit(source_commit)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp = Path(tempfile.mkdtemp(prefix=".devflow-dist-", dir=str(destination.parent)))
    try:
        _copy_payload(source_root, temp, version, source_commit)
        inventory = _inventory_from_output(temp, version, source_commit)
        (temp / DISTRIBUTION_PATH).write_bytes(canonical_json_bytes(inventory))
        verified = verify_distribution(temp, version=version, source_commit=source_commit)
        os.rename(temp, destination)
        return {
            **verified,
            "output": str(destination),
            "root": str(destination),
            "allow_dirty": allow_dirty,
        }
    except Exception:
        shutil.rmtree(temp, ignore_errors=True)
        raise


def _load_inventory(root: Path) -> tuple[dict[str, Any], bytes, str]:
    path = root / DISTRIBUTION_PATH
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "distribution inventory is missing", {"path": str(path)}) from exc
    data = parse_json_bytes(raw, "distribution inventory")
    if not isinstance(data, dict):
        raise DevflowError(INSTALL_MANIFEST_INVALID, "distribution inventory must be an object", {})
    if raw != canonical_json_bytes(data):
        raise DevflowError(INSTALL_MANIFEST_INVALID, "distribution inventory is not canonical", {})
    if data.get("schema") != DISTRIBUTION_SCHEMA:
        raise schema_error("distribution inventory", data.get("schema"), DISTRIBUTION_SCHEMA)
    if set(data) != {"schema", "version", "source_commit", "license", "files"}:
        raise DevflowError(INSTALL_MANIFEST_INVALID, "distribution inventory has an invalid shape", {"keys": sorted(data)})
    validate_version(data["version"])
    validate_commit(data["source_commit"])
    if data["license"] != "MIT":
        raise DevflowError(INSTALL_METADATA_INVALID, "distribution license must be MIT", {"license": data["license"]})
    data["files"] = validate_file_records(data["files"], include_distribution_metadata=False)
    validate_required_distribution(data["files"])
    return data, raw, sha256_bytes(raw)


def verify_distribution(
    root: str | Path,
    *,
    version: str | None = None,
    source_commit: str | None = None,
    inventory: dict[str, Any] | None = None,
) -> dict[str, Any]:
    directory = Path(root)
    if not directory.is_dir():
        raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "distribution directory is missing", {"path": str(directory)})
    data, raw, digest = _load_inventory(directory)
    if version is not None and data["version"] != validate_version(version):
        raise DevflowError(INSTALL_INVENTORY_MISMATCH, "distribution version does not match the pin", {})
    if source_commit is not None and data["source_commit"] != validate_commit(source_commit):
        raise DevflowError(INSTALL_INVENTORY_MISMATCH, "distribution source commit does not match the pin", {})
    if inventory is not None:
        if inventory.get("version") != data["version"] or inventory.get("source_commit") != data["source_commit"]:
            raise DevflowError(INSTALL_INVENTORY_MISMATCH, "prior inventory pin differs", {})
        if inventory.get("files") != data["files"]:
            raise DevflowError(INSTALL_INVENTORY_MISMATCH, "prior inventory file records differ", {})
    observed: set[str] = set()
    for record in data["files"]:
        path = directory / record["path"]
        try:
            stat = path.lstat()
        except OSError as exc:
            raise DevflowError(INSTALL_METADATA_MISSING, "distribution file is missing", {"path": record["path"]}) from exc
        if path.is_symlink() or not path.is_file():
            raise DevflowError(INSTALL_PATH_UNSAFE, "distribution file is not regular", {"path": record["path"]})
        if stat.st_size != record["size"] or file_sha256(path) != record["sha256"]:
            raise DevflowError(INSTALL_METADATA_INVALID, "distribution file hash/size mismatch", {"path": record["path"]})
        _reject_secret_content(path, record["path"])
        observed.add(record["path"])
    for path in _walk_payload(directory):
        rel = path.relative_to(directory).as_posix()
        if rel == DISTRIBUTION_PATH:
            continue
        if rel not in observed:
            raise DevflowError(INSTALL_METADATA_INVALID, "distribution has an unlisted file", {"path": rel})
    metadata_path = directory / METADATA_PATH
    try:
        metadata = parse_json_bytes(metadata_path.read_bytes(), "distribution metadata", max_bytes=4096)
    except OSError as exc:
        raise DevflowError(INSTALL_METADATA_MISSING, "distribution metadata is missing", {}) from exc
    if not isinstance(metadata, dict) or metadata.get("schema") != METADATA_SCHEMA:
        raise DevflowError(INSTALL_METADATA_INVALID, "distribution metadata is invalid", {})
    if (
        metadata.get("kit_version") != data["version"]
        or metadata.get("source_commit") != data["source_commit"]
        or metadata.get("license") != "MIT"
    ):
        raise DevflowError(INSTALL_METADATA_INVALID, "distribution metadata does not match the inventory", {})
    license_text = (directory / LICENSE_PATH).read_text(encoding="utf-8")
    if "MIT License" not in license_text:
        raise DevflowError(INSTALL_METADATA_INVALID, "LICENSE is not the expected MIT text", {})
    if not (directory / NOTICE_PATH).read_text(encoding="utf-8").strip():
        raise DevflowError(INSTALL_METADATA_INVALID, "THIRD_PARTY_NOTICES.md is empty", {})
    return {
        "schema": DISTRIBUTION_SCHEMA,
        "version": data["version"],
        "source_commit": data["source_commit"],
        "inventory": data,
        "distribution_sha256": digest,
        "files": data["files"],
        "root": str(directory),
    }


def load_distribution(
    root: str | Path,
    *,
    version: str,
    source_commit: str,
    prior_inventory: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return verify_distribution(root, version=version, source_commit=source_commit, inventory=prior_inventory)


def load_prior_inventory(path: str | Path) -> dict[str, Any]:
    raw = Path(path).read_bytes()
    data = parse_json_bytes(raw, "prior inventory")
    if not isinstance(data, dict) or data.get("schema") != DISTRIBUTION_SCHEMA:
        raise DevflowError(INSTALL_SCHEMA_UNSUPPORTED, "prior inventory schema is unsupported", {})
    if set(data) != {"schema", "version", "source_commit", "license", "files"}:
        raise DevflowError(INSTALL_MANIFEST_INVALID, "prior inventory has an invalid shape", {})
    validate_version(data["version"])
    validate_commit(data["source_commit"])
    data["files"] = validate_file_records(data["files"], include_distribution_metadata=False)
    validate_required_distribution(data["files"])
    return data


def verify_installed_distribution(
    root: str | Path,
    *,
    version: str | None = None,
    source_commit: str | None = None,
) -> dict[str, Any]:
    """Verify an installed project tree against its .devflow/distribution.json."""
    directory = Path(root)
    inventory_path = directory / DISTRIBUTION_PATH
    try:
        raw = inventory_path.read_bytes()
    except OSError as exc:
        raise DevflowError(INSTALL_METADATA_MISSING, "installed distribution inventory is missing", {}) from exc
    data = parse_json_bytes(raw, "installed distribution inventory")
    if not isinstance(data, dict) or data.get("schema") != DISTRIBUTION_SCHEMA:
        raise schema_error("installed distribution inventory", data.get("schema") if isinstance(data, dict) else None, DISTRIBUTION_SCHEMA)
    if set(data) != {"schema", "version", "source_commit", "license", "files"}:
        raise DevflowError(INSTALL_MANIFEST_INVALID, "installed distribution inventory has an invalid shape", {})
    validate_version(data["version"])
    validate_commit(data["source_commit"])
    data["files"] = validate_file_records(data["files"], include_distribution_metadata=False)
    validate_required_distribution(data["files"])
    if version is not None and data["version"] != validate_version(version):
        raise DevflowError(INSTALL_INVENTORY_MISMATCH, "installed distribution version differs", {})
    if source_commit is not None and data["source_commit"] != validate_commit(source_commit):
        raise DevflowError(INSTALL_INVENTORY_MISMATCH, "installed distribution source commit differs", {})
    for record in data["files"]:
        path = directory / record["path"]
        try:
            info = path.lstat()
        except OSError as exc:
            raise DevflowError(INSTALL_FILE_MISSING, "installed distribution file is missing", {"path": record["path"]}) from exc
        if path.is_symlink() or not path.is_file():
            raise DevflowError(INSTALL_PATH_UNSAFE, "installed distribution file is not regular", {"path": record["path"]})
        if info.st_size != record["size"] or file_sha256(path) != record["sha256"]:
            raise DevflowError(INSTALL_FILE_MODIFIED, "installed distribution file hash/size mismatch", {"path": record["path"]})
    return {
        "schema": DISTRIBUTION_SCHEMA,
        "version": data["version"],
        "source_commit": data["source_commit"],
        "inventory": data,
        "distribution_sha256": sha256_bytes(raw),
        "files": data["files"],
        "root": str(directory),
    }
