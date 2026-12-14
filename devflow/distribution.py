"""Deterministic distribution inventory build and verification.

The canonical source is copied into an installable distribution directory. The
inventory is written last and never lists itself; its digest is external.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from .errors import (
    INSTALL_CONFLICT,
    INSTALL_FILE_MISSING,
    INSTALL_FILE_MODIFIED,
    INSTALL_INVENTORY_MISMATCH,
    INSTALL_MANIFEST_INVALID,
    INSTALL_METADATA_INVALID,
    INSTALL_METADATA_MISSING,
    INSTALL_PATH_UNSAFE,
    INSTALL_SCHEMA_UNSUPPORTED,
    INSTALL_SOURCE_UNVERIFIED,
    DevflowError,
)
from .installation_contract import (
    DISTRIBUTION_PATH,
    DISTRIBUTION_SCHEMA,
    LICENSE_PATH,
    MAX_AGGREGATE_SIZE,
    MAX_FILES,
    METADATA_PATH,
    METADATA_SCHEMA,
    NOTICE_PATH,
    REQUIRED_SKILLS,
    _validate_path_components,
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
from .installation_fs import safe_join

SECRET_PATTERNS = (
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC |PGP )?PRIVATE KEY-----"),
)


def _reject_secret_content(path: Path, relative: str) -> None:
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "distribution payload is not UTF-8 text", {"path": relative}) from exc
    except OSError as exc:
        raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "distribution file is unreadable", {"path": relative}) from exc
    for pattern in SECRET_PATTERNS:
        if pattern.search(text):
            raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "distribution contains secret-like content", {"path": relative})



def _metadata(version: str, source_commit: str) -> dict[str, Any]:
    return {
        "schema": METADATA_SCHEMA,
        "kit_version": version,
        "source_commit": source_commit,
        "license": "MIT",
    }


def _git(root: Path, *args: str, text: bool = False) -> bytes | str:
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    result = subprocess.run(
        ["git", "--no-replace-objects", "-C", str(root), *args],
        capture_output=True,
        text=text,
        check=False,
        env=env,
    )
    if result.returncode != 0:
        stderr = result.stderr if text else result.stderr.decode("utf-8", "replace")
        raise DevflowError(
            INSTALL_SOURCE_UNVERIFIED,
            "Git source revision cannot be read",
            {"args": list(args), "returncode": result.returncode, "stderr": str(stderr)[:500]},
        )
    return result.stdout


def _resolve_git_source(root: Path, source_commit: str) -> list[tuple[str, bytes]]:
    """Return (installed_relative_path, bytes) from the exact Git commit tree."""
    try:
        top = str(_git(root, "rev-parse", "--show-toplevel", text=True)).strip()
    except DevflowError:
        raise
    if Path(top).resolve() != root.resolve():
        raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "source root must be the Git repository root", {"root": str(root)})
    head = str(_git(root, "rev-parse", "HEAD", text=True)).strip()
    if head != source_commit:
        raise DevflowError(
            INSTALL_SOURCE_UNVERIFIED,
            "source commit must be the checked-out HEAD revision",
            {"source_commit": source_commit, "head": head},
        )
    raw_tree = _git(root, "ls-tree", "-r", "-l", "-z", "--full-tree", source_commit)
    tree_entries: list[tuple[str, str]] = []
    seen: set[str] = set()
    total = 0
    for raw_entry in raw_tree.split(b"\0"):
        if not raw_entry:
            continue
        meta, _, path_bytes = raw_entry.partition(b"\t")
        try:
            mode, kind, object_id, size_text = meta.decode("ascii").split(" ", 3)
            path = path_bytes.decode("utf-8")
        except (UnicodeDecodeError, ValueError) as exc:
            raise DevflowError(INSTALL_PATH_UNSAFE, "source tree entry is not valid Git metadata", {}) from exc
        if kind != "blob" or mode not in {"100644", "100755"}:
            raise DevflowError(INSTALL_PATH_UNSAFE, "source tree contains a symlink, gitlink, or special file", {"path": path})
        try:
            size = int(size_text)
        except ValueError as exc:
            raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "source blob size is invalid", {"path": path}) from exc
        if size < 0:
            raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "source blob size is invalid", {"path": path})
        _validate_path_components(path)
        installed = _installed_path_for_source(path)
        if installed is None:
            if path.startswith("devflow/") or path.startswith("skills/"):
                raise DevflowError(INSTALL_PATH_UNSAFE, "source payload contains an unexpected path", {"path": path})
            continue
        if any(part == "__pycache__" or part.startswith(".") for part in installed.split("/")[2:]):
            raise DevflowError(INSTALL_PATH_UNSAFE, "source payload contains a cache or hidden path", {"path": path})
        total += size
        if total > MAX_AGGREGATE_SIZE:
            raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "source payload exceeds the aggregate size limit", {})
        if len(tree_entries) >= MAX_FILES:
            raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "source payload has too many files", {})
        if installed in seen:
            raise DevflowError(INSTALL_PATH_UNSAFE, "two source paths map to one installed path", {"path": path})
        seen.add(installed)
        tree_entries.append((installed, path))
    entries: list[tuple[str, bytes]] = []
    for installed, path in tree_entries:
        content = _git(root, "cat-file", "blob", "%s:%s" % (source_commit, path))
        entries.append((installed, content))
    return entries


def _installed_path_for_source(path: str) -> str | None:
    if path == "LICENSE":
        return LICENSE_PATH
    if path == "THIRD_PARTY_NOTICES.md":
        return NOTICE_PATH
    if path == "devflow/bin_launcher.py":
        return ".devflow/bin/devflow.py"
    if path.startswith("devflow/") and path.count("/") == 1 and path.endswith(".py"):
        return ".devflow/kit/" + path
    if path.startswith("skills/devflow-") and path.endswith(".md"):
        return ".claude/" + path
    if path.startswith("skills/_shared/references/") and path.endswith(".md"):
        return ".claude/" + path
    return None


def _extract_git_payload(root: Path, output: Path, version: str, source_commit: str) -> None:
    entries = _resolve_git_source(root, source_commit)
    installed = {path for path, _content in entries}
    for required in (
        LICENSE_PATH,
        NOTICE_PATH,
        ".devflow/bin/devflow.py",
        *[".claude/skills/%s/SKILL.md" % name for name in REQUIRED_SKILLS],
    ):
        if required not in installed:
            raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "source revision is missing a required file", {"path": required})
    if not any(path.startswith(".claude/skills/_shared/references/") for path in installed):
        raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "source revision has no shared references", {})
    for relative, content in sorted(entries):
        destination = output / relative
        try:
            destination.resolve(strict=False).relative_to(output.resolve())
        except (OSError, ValueError) as exc:
            raise DevflowError(INSTALL_PATH_UNSAFE, "installed path escapes the distribution root", {"path": relative}) from exc
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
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
        _extract_git_payload(source_root, temp, version, source_commit)
        inventory = _inventory_from_output(temp, version, source_commit)
        (temp / DISTRIBUTION_PATH).write_bytes(canonical_json_bytes(inventory))
        verified = verify_distribution(temp, version=version, source_commit=source_commit)
        os.rename(temp, destination)
        return {
            **verified,
            "output": str(destination),
            "root": str(destination),
        }
    except Exception:
        shutil.rmtree(temp, ignore_errors=True)
        raise


def _load_inventory(root: Path) -> tuple[dict[str, Any], bytes, str]:
    path = safe_join(root, DISTRIBUTION_PATH)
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
    expected_digest: str | None = None,
) -> dict[str, Any]:
    directory = Path(root)
    if not directory.is_dir():
        raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "distribution directory is missing", {"path": str(directory)})
    data, raw, digest = _load_inventory(directory)
    if expected_digest is not None:
        from .installation_contract import validate_digest

        if digest != validate_digest(expected_digest):
            raise DevflowError(INSTALL_INVENTORY_MISMATCH, "distribution digest does not match the trusted pin", {})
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
        path = safe_join(directory, record["path"])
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
    metadata_path = safe_join(directory, METADATA_PATH)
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
    license_text = safe_join(directory, LICENSE_PATH).read_text(encoding="utf-8")
    if "MIT License" not in license_text:
        raise DevflowError(INSTALL_METADATA_INVALID, "LICENSE is not the expected MIT text", {})
    if not safe_join(directory, NOTICE_PATH).read_text(encoding="utf-8").strip():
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
    expected_digest: str | None = None,
) -> dict[str, Any]:
    return verify_distribution(
        root,
        version=version,
        source_commit=source_commit,
        inventory=prior_inventory,
        expected_digest=expected_digest,
    )


def load_prior_inventory(path: str | Path) -> dict[str, Any]:
    raw = Path(path).read_bytes()
    data = parse_json_bytes(raw, "prior inventory")
    if not isinstance(data, dict) or data.get("schema") != DISTRIBUTION_SCHEMA:
        raise DevflowError(INSTALL_SCHEMA_UNSUPPORTED, "prior inventory schema is unsupported", {})
    if set(data) != {"schema", "version", "source_commit", "license", "files"}:
        raise DevflowError(INSTALL_MANIFEST_INVALID, "prior inventory has an invalid shape", {})
    validate_version(data["version"])
    validate_commit(data["source_commit"])
    if data["license"] != "MIT":
        raise DevflowError(INSTALL_METADATA_INVALID, "prior inventory license must be MIT", {"license": data["license"]})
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
    inventory_path = safe_join(directory, DISTRIBUTION_PATH)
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
        path = safe_join(directory, record["path"])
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
