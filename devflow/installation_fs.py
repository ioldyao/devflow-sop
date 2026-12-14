"""Filesystem safety helpers for project-local installation operations."""

from __future__ import annotations

import hashlib
import os
import stat
import tempfile
from pathlib import Path, PurePosixPath
from typing import Any

from .errors import INSTALL_CONFLICT, INSTALL_PATH_UNSAFE, DevflowError
from .installation_contract import validate_config_rel_path, validate_metadata_rel_path, validate_rel_path


def _is_linklike(path: Path) -> bool:
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return False
    if stat.S_ISLNK(mode):
        return True
    # Windows reparse points, including junctions, carry FILE_ATTRIBUTE_REPARSE_POINT.
    attributes = getattr(path.lstat(), "st_file_attributes", 0)
    return bool(attributes & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def safe_join(root: str | Path, relative: str) -> Path:
    validate_rel_path(relative)
    base = Path(root).resolve(strict=True)
    if not base.is_dir():
        raise DevflowError(INSTALL_PATH_UNSAFE, "project root is not a directory", {})
    current = base
    parts = PurePosixPath(relative).parts
    for index, part in enumerate(parts):
        current = current / part
        if _is_linklike(current):
            raise DevflowError(INSTALL_PATH_UNSAFE, "managed path contains a symlink/reparse point", {"path": relative})
        try:
            current.resolve(strict=False).relative_to(base)
        except (OSError, ValueError) as exc:
            raise DevflowError(INSTALL_PATH_UNSAFE, "managed path escapes project root", {"path": relative}) from exc
        if index < len(parts) - 1 and current.exists() and not current.is_dir():
            raise DevflowError(INSTALL_PATH_UNSAFE, "managed parent is not a directory", {"path": relative})
    return current


def safe_source_join(root: str | Path, relative: str) -> Path:
    validate_rel_path(relative)
    base = Path(root).resolve(strict=True)
    current = base
    for part in PurePosixPath(relative).parts:
        current = current / part
        if _is_linklike(current):
            raise DevflowError(INSTALL_PATH_UNSAFE, "source path contains a symlink/reparse point", {"path": relative})
        try:
            current.resolve(strict=False).relative_to(base)
        except (OSError, ValueError) as exc:
            raise DevflowError(INSTALL_PATH_UNSAFE, "source path escapes distribution", {"path": relative}) from exc
    return current


def safe_config_join(root: str | Path, relative: str) -> Path:
    validate_config_rel_path(relative)
    return _safe_join_checked(root, relative)


def safe_metadata_join(root: str | Path, relative: str) -> Path:
    validate_metadata_rel_path(relative)
    return _safe_join_checked(root, relative)


def _safe_join_checked(root: str | Path, relative: str) -> Path:
    base = Path(root).resolve(strict=True)
    current = base
    parts = PurePosixPath(relative).parts
    for index, part in enumerate(parts):
        current = current / part
        if _is_linklike(current):
            raise DevflowError(INSTALL_PATH_UNSAFE, "path contains a symlink/reparse point", {"path": relative})
        try:
            current.resolve(strict=False).relative_to(base)
        except (OSError, ValueError) as exc:
            raise DevflowError(INSTALL_PATH_UNSAFE, "path escapes project root", {"path": relative}) from exc
        if index < len(parts) - 1 and current.exists() and not current.is_dir():
            raise DevflowError(INSTALL_PATH_UNSAFE, "metadata parent is not a directory", {"path": relative})
    try:
        final_info = current.lstat()
    except FileNotFoundError:
        return current
    if stat.S_ISREG(final_info.st_mode) and getattr(final_info, "st_nlink", 1) > 1:
        raise DevflowError(INSTALL_PATH_UNSAFE, "path is a multiply linked regular file", {"path": relative})
    return current


def hash_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def regular_file_state(path: Path) -> tuple[str, os.stat_result | None]:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return "absent", None
    except OSError:
        return "unknown", None
    if _is_linklike(path) or not stat.S_ISREG(info.st_mode):
        return "unsafe_type", info
    if getattr(info, "st_nlink", 1) > 1:
        return "unsafe_type", info
    return "regular", info


def _write_all(fd: int, source: Path) -> None:
    with source.open("rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            view = memoryview(chunk)
            while view:
                written = os.write(fd, view)
                view = view[written:]
    os.fsync(fd)


def publish_no_clobber(temp_path: Path, destination: Path) -> None:
    """Atomically create destination only if absent, never replace it."""
    try:
        os.link(temp_path, destination, follow_symlinks=False)
    except FileExistsError as exc:
        raise DevflowError(INSTALL_CONFLICT, "destination appeared before no-clobber publication", {"path": str(destination)}) from exc
    except (NotImplementedError, OSError) as exc:
        # O_EXCL fallback writes directly to an exclusive file. If publication
        # semantics cannot be obtained, fail closed rather than use replace.
        if isinstance(exc, OSError) and exc.errno not in {
            getattr(os, "ENOTSUP", 95), 95, 38, 45,
        }:
            raise
        try:
            fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        except FileExistsError as race:
            raise DevflowError(INSTALL_CONFLICT, "destination appeared before exclusive create", {"path": str(destination)}) from race
        except OSError as fallback_exc:
            raise DevflowError(INSTALL_PATH_UNSAFE, "platform cannot provide no-clobber create", {"path": str(destination)}) from fallback_exc
        try:
            with temp_path.open("rb") as handle:
                while True:
                    chunk = handle.read(1024 * 1024)
                    if not chunk:
                        break
                    view = memoryview(chunk)
                    while view:
                        written = os.write(fd, view)
                        view = view[written:]
            os.fsync(fd)
        finally:
            os.close(fd)


def create_no_clobber(root: str | Path, relative: str, source: str | Path) -> dict[str, Any]:
    destination = safe_join(root, relative)
    source_path = Path(source)
    state, _info = regular_file_state(destination)
    if state != "absent":
        raise DevflowError(INSTALL_CONFLICT, "destination is not absent", {"path": relative, "state": state})
    destination.parent.mkdir(parents=True, exist_ok=True)
    # Re-check all parents after creation; a concurrent path swap is refused.
    destination = safe_join(root, relative)
    temp_fd, temp_name = tempfile.mkstemp(prefix=".devflow-new-", dir=str(destination.parent))
    temp_path = Path(temp_name)
    try:
        try:
            _write_all(temp_fd, source_path)
        finally:
            os.close(temp_fd)
        source_hash = hash_file(source_path)
        if hash_file(temp_path) != source_hash:
            raise DevflowError(INSTALL_PATH_UNSAFE, "temporary copy hash mismatch", {"path": relative})
        publish_no_clobber(temp_path, destination)
        if hash_file(destination) != source_hash:
            raise DevflowError(INSTALL_PATH_UNSAFE, "created file failed post-write verification", {"path": relative})
        return {"path": relative, "state": "created_confirmed", "sha256": source_hash}
    finally:
        try:
            temp_path.unlink()
        except FileNotFoundError:
            pass


def replace_verified(
    root: str | Path,
    relative: str,
    source: str | Path,
    expected_old_hash: str,
) -> dict[str, Any]:
    destination = safe_join(root, relative)
    state, info = regular_file_state(destination)
    if state != "regular" or info is None or hash_file(destination) != expected_old_hash:
        raise DevflowError(INSTALL_CONFLICT, "owned destination changed before replacement", {"path": relative, "state": state})
    destination = safe_join(root, relative)
    state2, info2 = regular_file_state(destination)
    if state2 != "regular" or info2 is None or info.st_ino != info2.st_ino or info.st_dev != info2.st_dev:
        raise DevflowError(INSTALL_CONFLICT, "owned destination identity changed before replacement", {"path": relative})
    if hash_file(destination) != expected_old_hash:
        raise DevflowError(INSTALL_CONFLICT, "owned destination hash changed before replacement", {"path": relative})
    temp_fd, temp_name = tempfile.mkstemp(prefix=".devflow-replace-", dir=str(destination.parent))
    temp_path = Path(temp_name)
    try:
        try:
            _write_all(temp_fd, Path(source))
        finally:
            os.close(temp_fd)
        new_hash = hash_file(temp_path)
        # Final pre-replace check narrows but cannot eliminate TOCTOU.
        state3, info3 = regular_file_state(destination)
        if state3 != "regular" or info3 is None or info3.st_ino != info2.st_ino or info3.st_dev != info2.st_dev:
            raise DevflowError(INSTALL_CONFLICT, "destination identity changed at replace boundary", {"path": relative})
        if hash_file(destination) != expected_old_hash:
            raise DevflowError(INSTALL_CONFLICT, "destination hash changed at replace boundary", {"path": relative})
        os.replace(temp_path, destination)
        if hash_file(destination) != new_hash:
            raise DevflowError(INSTALL_PATH_UNSAFE, "replacement failed post-write verification", {"path": relative})
        return {"path": relative, "state": "replaced_confirmed", "sha256": new_hash}
    finally:
        try:
            temp_path.unlink()
        except FileNotFoundError:
            pass


def unlink_verified(root: str | Path, relative: str, expected_hash: str) -> dict[str, Any]:
    destination = safe_join(root, relative)
    state, info = regular_file_state(destination)
    if state != "regular" or info is None or hash_file(destination) != expected_hash:
        raise DevflowError(INSTALL_CONFLICT, "owned file changed before deletion", {"path": relative, "state": state})
    state2, info2 = regular_file_state(destination)
    if state2 != "regular" or info2 is None or (info.st_ino, info.st_dev) != (info2.st_ino, info2.st_dev):
        raise DevflowError(INSTALL_CONFLICT, "owned file identity changed before deletion", {"path": relative})
    if hash_file(destination) != expected_hash:
        raise DevflowError(INSTALL_CONFLICT, "owned file hash changed before deletion", {"path": relative})
    destination.unlink()
    return {"path": relative, "state": "deleted_confirmed"}


def copy_metadata_no_clobber(root: str | Path, relative: str, payload: bytes) -> dict[str, Any]:
    temp_fd, temp_name = tempfile.mkstemp(prefix=".devflow-meta-", dir=str(Path(root)))
    temp_path = Path(temp_name)
    try:
        with os.fdopen(temp_fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        return create_no_clobber(root, relative, temp_path)
    finally:
        try:
            temp_path.unlink()
        except FileNotFoundError:
            pass


def remove_empty_directory(path: Path) -> bool:
    try:
        path.rmdir()
        return True
    except OSError:
        return False
