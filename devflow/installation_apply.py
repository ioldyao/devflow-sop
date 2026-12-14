"""Bounded installation operation journal and apply/recovery operations."""

from __future__ import annotations

import os
import tempfile
import uuid
from pathlib import Path
from typing import Any

from .errors import (
    INSTALL_CONFLICT,
    INSTALL_JOURNAL_INVALID,
    INSTALL_RECOVERY_REQUIRED,
    DevflowError,
)
from .installation_contract import (
    DISTRIBUTION_PATH,
    INSTALL_MANIFEST_PATH,
    JOURNAL_PATH,
    JOURNAL_SCHEMA,
    MAX_DOCUMENT_BYTES,
    canonical_json_bytes,
    now_utc,
    parse_json_bytes,
    sha256_bytes,
)
from .installation_fs import (
    create_no_clobber,
    hash_file,
    remove_empty_directory,
    replace_verified,
    safe_source_join,
    unlink_verified,
)
from .installation_manifest import manifest_bytes, manifest_from_distribution, verify_installed_files
from .installation_plan import plan_install, plan_uninstall, plan_upgrade


def _journal_path(root: Path) -> Path:
    return root / JOURNAL_PATH


def _read_journal(root: Path) -> dict[str, Any] | None:
    path = _journal_path(root)
    if not path.exists():
        return None
    try:
        raw = path.read_bytes()
        data = parse_json_bytes(raw, "installation journal", MAX_DOCUMENT_BYTES)
    except (OSError, DevflowError) as exc:
        raise DevflowError(INSTALL_JOURNAL_INVALID, "installation journal cannot be read", {}) from exc
    if not isinstance(data, dict) or data.get("schema") != JOURNAL_SCHEMA:
        raise DevflowError(INSTALL_JOURNAL_INVALID, "installation journal schema is invalid", {})
    if set(data) != {"schema", "operation_id", "operation", "started_at", "previous_manifest_sha256", "target", "paths"}:
        raise DevflowError(INSTALL_JOURNAL_INVALID, "installation journal shape is invalid", {})
    if not isinstance(data["paths"], list) or len(data["paths"]) > 2000:
        raise DevflowError(INSTALL_JOURNAL_INVALID, "installation journal path list is invalid", {})
    return data


def _write_journal(root: Path, journal: dict[str, Any], *, create: bool) -> None:
    path = _journal_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = canonical_json_bytes(journal)
    if len(payload) > MAX_DOCUMENT_BYTES:
        raise DevflowError(INSTALL_RECOVERY_REQUIRED, "installation journal exceeds size limit", {})
    fd, name = tempfile.mkstemp(prefix=".devflow-journal-", dir=str(path.parent))
    temp = Path(name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        if create:
            try:
                os.link(temp, path, follow_symlinks=False)
            except FileExistsError as exc:
                raise DevflowError(INSTALL_RECOVERY_REQUIRED, "an installation journal already exists", {}) from exc
        else:
            os.replace(temp, path)
    finally:
        try:
            temp.unlink()
        except FileNotFoundError:
            pass


def _new_journal(operation: str, plan: dict[str, Any], previous_manifest: bytes | None) -> dict[str, Any]:
    records = []
    for item in plan.get("items", []):
        action = item.get("action")
        if action not in {"create", "replace", "delete"} or item.get("role") == "distribution_metadata":
            continue
        records.append(
            {
                "path": item["path"],
                "role": item["role"],
                "action": action,
                "pre_state": "absent" if action == "create" else "owned_hash:%s" % item.get("expected_old_sha256", item.get("sha256")),
                "expected_sha256": item["sha256"],
                "planned_at": now_utc(),
                "attempt_started_at": None,
                "completed_at": None,
                "observed_after": None,
                "status": "planned",
            }
        )
    return {
        "schema": JOURNAL_SCHEMA,
        "operation_id": str(uuid.uuid4()),
        "operation": operation,
        "started_at": now_utc(),
        "previous_manifest_sha256": sha256_bytes(previous_manifest) if previous_manifest else None,
        "target": {
            "version": plan.get("to_version", plan.get("version")),
            "source_commit": plan.get("source_commit"),
            "distribution_sha256": plan.get("distribution_sha256"),
        },
        "paths": records,
    }


def _copy_result(result: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in result.items() if key != "manifest_payload"}


def _read_manifest_bytes(root: Path) -> bytes | None:
    try:
        return (root / INSTALL_MANIFEST_PATH).read_bytes()
    except FileNotFoundError:
        return None


def _mark_attempt(journal: dict[str, Any], relative: str) -> dict[str, Any]:
    for entry in journal["paths"]:
        if entry["path"] == relative:
            entry["attempt_started_at"] = now_utc()
            entry["status"] = "attempted"
            return entry
    raise DevflowError(INSTALL_JOURNAL_INVALID, "journal path was not planned", {"path": relative})


def _mark_complete(journal: dict[str, Any], relative: str, state: str, observed: str | None) -> None:
    for entry in journal["paths"]:
        if entry["path"] == relative:
            entry["completed_at"] = now_utc()
            entry["observed_after"] = observed
            entry["status"] = state
            return
    raise DevflowError(INSTALL_JOURNAL_INVALID, "journal path was not planned", {"path": relative})


def _source_path(distribution_root: Path, relative: str) -> Path:
    return safe_source_join(distribution_root, relative)


def _execute_payload(root: Path, source_root: Path, plan: dict[str, Any], journal: dict[str, Any]) -> list[dict[str, Any]]:
    completed: list[dict[str, Any]] = []
    for item in plan.get("items", []):
        action = item.get("action")
        if action not in {"create", "replace", "delete"} or item.get("role") == "distribution_metadata":
            continue
        entry = _mark_attempt(journal, item["path"])
        _write_journal(root, journal, create=False)
        try:
            if action == "create":
                result = create_no_clobber(root, item["path"], _source_path(source_root, item["path"]))
            elif action == "replace":
                result = replace_verified(root, item["path"], _source_path(source_root, item["path"]), item["expected_old_sha256"])
            else:
                result = unlink_verified(root, item["path"], item["sha256"])
            observed = None if action == "delete" else hash_file(root / item["path"])
            _mark_complete(journal, item["path"], result["state"], observed)
            _write_journal(root, journal, create=False)
            completed.append(result)
        except Exception:
            entry["status"] = "unknown"
            entry["observed_after"] = "unresolved"
            _write_journal(root, journal, create=False)
            raise
    return completed


def _write_manifest(root: Path, payload: bytes, expected_old: bytes | None) -> None:
    path = root / INSTALL_MANIFEST_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".devflow-manifest-", dir=str(path.parent))
    temp = Path(name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        if _read_manifest_bytes(root) != expected_old:
            raise DevflowError(INSTALL_CONFLICT, "installation manifest changed during operation", {})
        os.replace(temp, path)
    finally:
        try:
            temp.unlink()
        except FileNotFoundError:
            pass


def _write_distribution_metadata(root: Path, source_root: Path, distribution: dict[str, Any], prior_hash: str | None) -> dict[str, Any]:
    source = _source_path(source_root, DISTRIBUTION_PATH)
    if prior_hash is None:
        return create_no_clobber(root, DISTRIBUTION_PATH, source)
    return replace_verified(root, DISTRIBUTION_PATH, source, prior_hash)


def _outcome_from_journal(journal: dict[str, Any]) -> str:
    return "unknown" if any(item.get("status") == "unknown" for item in journal["paths"]) else "partial_success"


def _failure(plan: dict[str, Any], exc: Exception | None = None, *, journal: dict[str, Any] | None = None) -> dict[str, Any]:
    report = {
        **_copy_result(plan),
        "outcome": _outcome_from_journal(journal) if journal else "confirmed_failure",
        "writes_performed": bool(journal),
        "journal": JOURNAL_PATH if journal else None,
    }
    if exc is not None:
        report["error"] = getattr(exc, "code", type(exc).__name__)
    return report


def _journal_refusal(plan: dict[str, Any], exc: DevflowError | None = None) -> dict[str, Any]:
    return {
        **_copy_result(plan),
        "outcome": "confirmed_failure",
        "writes_performed": False,
        "error": (exc.to_dict() if exc else {"code": INSTALL_RECOVERY_REQUIRED, "message": "an interrupted operation requires reconciliation"}),
        "journal": JOURNAL_PATH,
    }


def _finalize(
    root: Path,
    source: Path,
    distribution: dict[str, Any],
    manifest: dict[str, Any],
    prior_distribution_hash: str | None,
    previous_manifest: bytes | None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    dist_result = _write_distribution_metadata(root, source, distribution, prior_distribution_hash)
    manifest["installed_at"] = now_utc()
    _write_manifest(root, manifest_bytes(manifest), previous_manifest)
    verified = verify_installed_files(root, manifest)
    bad = [record for record in verified if record["state"] != "verified"]
    if bad:
        raise DevflowError(INSTALL_RECOVERY_REQUIRED, "post-operation verification failed", {"paths": [x["path"] for x in bad]})
    _journal_path(root).unlink()
    return dist_result, verified


def _existing_journal(root: Path) -> tuple[dict[str, Any] | None, DevflowError | None]:
    try:
        return _read_journal(root), None
    except DevflowError as exc:
        return None, exc


def apply_install(
    root: str | Path,
    source_root: str | Path,
    distribution: dict[str, Any],
    prior_manifest: dict[str, Any] | None = None,
) -> dict[str, Any]:
    project_root = Path(root).resolve(strict=True)
    source = Path(source_root).resolve(strict=True)
    plan = plan_install(project_root, distribution, prior_manifest)
    existing, journal_error = _existing_journal(project_root)
    if journal_error is not None or existing:
        return _journal_refusal(plan, journal_error)
    if plan["conflicts"]:
        return {**_copy_result(plan), "outcome": "confirmed_failure", "writes_performed": False, "applied": []}
    previous_bytes = _read_manifest_bytes(project_root)
    journal = _new_journal("install", plan, previous_bytes)
    _write_journal(project_root, journal, create=True)
    applied: list[dict[str, Any]] = []
    try:
        applied = _execute_payload(project_root, source, plan, journal)
        old_distribution_hash = None
        for record in prior_manifest["files"] if prior_manifest else []:
            if record["path"] == DISTRIBUTION_PATH:
                old_distribution_hash = record["sha256"]
                break
        dist_result, verified = _finalize(
            project_root,
            source,
            distribution,
            plan["manifest_payload"],
            old_distribution_hash,
            previous_bytes,
        )
        return {**_copy_result(plan), "outcome": "confirmed_success", "writes_performed": True, "applied": applied + [dist_result], "verified": verified}
    except Exception as exc:
        return {**_failure(plan, exc, journal=journal), "applied": applied}


def apply_upgrade(
    root: str | Path,
    old_manifest: dict[str, Any],
    old_inventory: dict[str, Any],
    source_root: str | Path,
    new_distribution: dict[str, Any],
) -> dict[str, Any]:
    project_root = Path(root).resolve(strict=True)
    source = Path(source_root).resolve(strict=True)
    plan = plan_upgrade(project_root, old_manifest, old_inventory, new_distribution)
    existing, journal_error = _existing_journal(project_root)
    if journal_error is not None or existing:
        return _journal_refusal(plan, journal_error)
    if plan["conflicts"]:
        return {**_copy_result(plan), "outcome": "confirmed_failure", "writes_performed": False, "applied": []}
    previous_bytes = _read_manifest_bytes(project_root)
    journal = _new_journal("upgrade", plan, previous_bytes)
    _write_journal(project_root, journal, create=True)
    applied: list[dict[str, Any]] = []
    try:
        applied = _execute_payload(project_root, source, plan, journal)
        old_dist = next((r for r in old_manifest["files"] if r["path"] == DISTRIBUTION_PATH), None)
        dist_result, verified = _finalize(
            project_root,
            source,
            new_distribution,
            plan["manifest_payload"],
            old_dist["sha256"] if old_dist else None,
            previous_bytes,
        )
        return {**_copy_result(plan), "outcome": "confirmed_success", "writes_performed": True, "applied": applied + [dist_result], "verified": verified}
    except Exception as exc:
        return {**_failure(plan, exc, journal=journal), "applied": applied}


def apply_uninstall(root: str | Path, manifest: dict[str, Any], inventory: dict[str, Any]) -> dict[str, Any]:
    project_root = Path(root).resolve(strict=True)
    plan = plan_uninstall(project_root, manifest, inventory)
    existing, journal_error = _existing_journal(project_root)
    if journal_error is not None or existing:
        return _journal_refusal(plan, journal_error)
    previous_bytes = _read_manifest_bytes(project_root)
    journal = _new_journal("uninstall", plan, previous_bytes)
    _write_journal(project_root, journal, create=True)
    applied: list[dict[str, Any]] = []
    try:
        for item in plan["items"]:
            if item["action"] != "delete" or item["role"] == "distribution_metadata":
                continue
            _mark_attempt(journal, item["path"])
            _write_journal(project_root, journal, create=False)
            result = unlink_verified(project_root, item["path"], item["sha256"])
            _mark_complete(journal, item["path"], result["state"], None)
            _write_journal(project_root, journal, create=False)
            applied.append(result)
        if any(item["action"] == "preserve" for item in plan["items"]):
            return {**plan, "outcome": "partial_success", "writes_performed": True, "applied": applied, "journal": JOURNAL_PATH, "manifest_preserved": True}
        metadata = next((r for r in manifest["files"] if r["path"] == DISTRIBUTION_PATH), None)
        if metadata:
            applied.append(unlink_verified(project_root, DISTRIBUTION_PATH, metadata["sha256"]))
        manifest_path = project_root / INSTALL_MANIFEST_PATH
        if previous_bytes is None or manifest_path.read_bytes() != previous_bytes:
            raise DevflowError(INSTALL_CONFLICT, "installation manifest changed during uninstall", {})
        manifest_path.unlink()
        applied.append({"path": INSTALL_MANIFEST_PATH, "state": "deleted_confirmed"})
        removed_dirs: list[str] = []
        for relative in sorted(plan.get("directories", []), key=len, reverse=True):
            if remove_empty_directory(project_root / relative):
                removed_dirs.append(relative)
        _journal_path(project_root).unlink()
        if remove_empty_directory(project_root / ".devflow"):
            removed_dirs.append(".devflow")
        return {**plan, "outcome": "confirmed_success", "writes_performed": True, "applied": applied, "removed_directories": removed_dirs}
    except Exception as exc:
        return {**_failure(plan, exc, journal=journal), "applied": applied}


def recover_journal(project_root: str | Path) -> dict[str, Any]:
    root = Path(project_root).resolve(strict=True)
    try:
        journal = _read_journal(root)
    except DevflowError as exc:
        return {"state": "invalid_journal", "journal": JOURNAL_PATH, "error": exc.to_dict(), "paths": []}
    if journal is None:
        return {"state": "clean", "paths": []}
    report = []
    for item in journal["paths"]:
        path = root / item["path"]
        try:
            current_hash = hash_file(path) if path.is_file() and not path.is_symlink() else None
        except OSError:
            current_hash = None
        if item["status"] in {"created_confirmed", "replaced_confirmed"} and current_hash == item.get("expected_sha256"):
            state = item["status"]
        elif item["status"] == "deleted_confirmed" and not path.exists():
            state = "deleted_confirmed"
        elif item["status"] == "planned" and not path.exists():
            state = "planned"
        else:
            state = "unknown"
        report.append({"path": item["path"], "status": item["status"], "observed_state": state, "observed_sha256": current_hash})
    return {"state": "operation_incomplete", "journal": JOURNAL_PATH, "operation": journal["operation"], "paths": report}
