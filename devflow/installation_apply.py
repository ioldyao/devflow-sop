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
    INSTALL_METADATA_INVALID,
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
    role_for_path,
    sha256_bytes,
    validate_commit,
    validate_digest,
    validate_rel_path,
    validate_version,
)
from .installation_fs import (
    create_no_clobber,
    hash_file,
    publish_no_clobber,
    regular_file_state,
    replace_verified,
    safe_join,
    safe_metadata_join,
    safe_source_join,
    unlink_verified,
)
from .installation_manifest import (
    manifest_bytes,
    manifest_from_distribution,
    validate_manifest,
    verify_installed_files,
)
from .installation_plan import plan_install, plan_uninstall, plan_upgrade


def _journal_path(root: Path) -> Path:
    return safe_metadata_join(root, JOURNAL_PATH)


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
    if raw != canonical_json_bytes(data):
        raise DevflowError(INSTALL_JOURNAL_INVALID, "installation journal is not canonical", {})
    if set(data) != {"schema", "operation_id", "operation", "started_at", "previous_manifest_sha256", "target", "paths"}:
        raise DevflowError(INSTALL_JOURNAL_INVALID, "installation journal shape is invalid", {})
    if data.get("operation") not in {"install", "upgrade", "uninstall"}:
        raise DevflowError(INSTALL_JOURNAL_INVALID, "installation journal operation is invalid", {})
    if not isinstance(data.get("operation_id"), str) or not data["operation_id"] or len(data["operation_id"]) > 128:
        raise DevflowError(INSTALL_JOURNAL_INVALID, "installation journal operation id is invalid", {})
    if not isinstance(data.get("started_at"), str):
        raise DevflowError(INSTALL_JOURNAL_INVALID, "installation journal start time is invalid", {})
    if data.get("previous_manifest_sha256") is not None:
        validate_digest(data["previous_manifest_sha256"])
    target = data.get("target")
    if not isinstance(target, dict) or set(target) != {"version", "source_commit", "distribution_sha256"}:
        raise DevflowError(INSTALL_JOURNAL_INVALID, "installation journal target is invalid", {})
    target["version"] = validate_version(target["version"])
    target["source_commit"] = validate_commit(target["source_commit"])
    target["distribution_sha256"] = validate_digest(target["distribution_sha256"])
    if not isinstance(data["paths"], list) or not data["paths"] or len(data["paths"]) > 2000:
        raise DevflowError(INSTALL_JOURNAL_INVALID, "installation journal path list is invalid", {})
    allowed_status = {"planned", "attempted", "created_confirmed", "replaced_confirmed", "deleted_confirmed", "conflict", "unknown"}
    completed_status = {"create": "created_confirmed", "replace": "replaced_confirmed", "delete": "deleted_confirmed"}
    seen_paths: set[str] = set()
    for entry in data["paths"]:
        if not isinstance(entry, dict) or set(entry) != {
            "path", "role", "action", "pre_state", "expected_sha256",
            "planned_at", "attempt_started_at", "completed_at", "observed_after", "status",
        }:
            raise DevflowError(INSTALL_JOURNAL_INVALID, "journal path entry is invalid", {})
        path = validate_rel_path(entry["path"])
        if path in seen_paths:
            raise DevflowError(INSTALL_JOURNAL_INVALID, "journal path is duplicated", {"path": path})
        seen_paths.add(path)
        if (
            role_for_path(path) != entry["role"]
            or entry["role"] == "distribution_metadata"
            or entry["action"] not in {"create", "replace", "delete"}
        ):
            raise DevflowError(INSTALL_JOURNAL_INVALID, "journal path/role/action is invalid", {"path": path})
        if entry["status"] not in allowed_status:
            raise DevflowError(INSTALL_JOURNAL_INVALID, "journal status is invalid", {"path": path})
        if entry["status"] in {"created_confirmed", "replaced_confirmed", "deleted_confirmed"} and entry["status"] != completed_status[entry["action"]]:
            raise DevflowError(INSTALL_JOURNAL_INVALID, "journal completion status does not match its action", {"path": path})
        validate_digest(entry["expected_sha256"])
        if not isinstance(entry["pre_state"], str) or not entry["pre_state"]:
            raise DevflowError(INSTALL_JOURNAL_INVALID, "journal pre-state is invalid", {"path": path})
        for field in ("planned_at", "attempt_started_at", "completed_at", "observed_after"):
            if entry[field] is not None and not isinstance(entry[field], str):
                raise DevflowError(INSTALL_JOURNAL_INVALID, "journal timestamp/observation is invalid", {"path": path})
    return data


def _read_journal_bytes(root: Path) -> bytes | None:
    path = _journal_path(root)
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _write_journal(
    root: Path,
    journal: dict[str, Any],
    *,
    create: bool,
    expected_previous: bytes | None = None,
) -> bytes:
    path = _journal_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path = _journal_path(root)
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
                publish_no_clobber(temp, path)
            except DevflowError as exc:
                raise DevflowError(INSTALL_RECOVERY_REQUIRED, "an installation journal already exists", {}) from exc
        else:
            if _read_journal_bytes(root) != expected_previous:
                raise DevflowError(INSTALL_RECOVERY_REQUIRED, "installation journal changed during operation", {})
            os.replace(temp, path)
    finally:
        try:
            temp.unlink()
        except FileNotFoundError:
            pass
    return payload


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
    path = safe_metadata_join(root, INSTALL_MANIFEST_PATH)
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise DevflowError(INSTALL_METADATA_INVALID, "installation manifest cannot be read", {}) from exc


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


def _execute_payload(
    root: Path,
    source_root: Path,
    plan: dict[str, Any],
    journal: dict[str, Any],
    completed: list[dict[str, Any]],
) -> None:
    for item in plan.get("items", []):
        action = item.get("action")
        if action not in {"create", "replace", "delete"} or item.get("role") == "distribution_metadata":
            continue
        previous = _read_journal_bytes(root)
        entry = _mark_attempt(journal, item["path"])
        last_written = _write_journal(root, journal, create=False, expected_previous=previous)
        try:
            if action == "create":
                result = create_no_clobber(root, item["path"], _source_path(source_root, item["path"]))
            elif action == "replace":
                result = replace_verified(root, item["path"], _source_path(source_root, item["path"]), item["expected_old_sha256"])
            else:
                result = unlink_verified(root, item["path"], item["sha256"])
            observed = None if action == "delete" else hash_file(safe_join(root, item["path"]))
            previous = _read_journal_bytes(root)
            _mark_complete(journal, item["path"], result["state"], observed)
            last_written = _write_journal(root, journal, create=False, expected_previous=previous)
            completed.append(result)
        except Exception:
            entry["status"] = "unknown"
            entry["observed_after"] = "unresolved"
            try:
                _write_journal(root, journal, create=False, expected_previous=last_written)
            except DevflowError:
                pass
            raise


def _write_manifest(root: Path, payload: bytes, expected_old: bytes | None) -> None:
    path = safe_metadata_join(root, INSTALL_MANIFEST_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    path = safe_metadata_join(root, INSTALL_MANIFEST_PATH)
    fd, name = tempfile.mkstemp(prefix=".devflow-manifest-", dir=str(path.parent))
    temp = Path(name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        if _read_manifest_bytes(root) != expected_old:
            raise DevflowError(INSTALL_CONFLICT, "installation manifest changed during operation", {})
        if expected_old is None:
            try:
                publish_no_clobber(temp, path)
            except DevflowError as exc:
                raise DevflowError(INSTALL_CONFLICT, "installation manifest appeared after preflight", {}) from exc
        else:
            os.replace(temp, path)
    finally:
        try:
            temp.unlink()
        except FileNotFoundError:
            pass


def _write_distribution_metadata(root: Path, source_root: Path, distribution: dict[str, Any], prior_hash: str | None) -> dict[str, Any]:
    source = _source_path(source_root, DISTRIBUTION_PATH)
    target = safe_join(root, DISTRIBUTION_PATH)
    if prior_hash is None:
        state, _ = regular_file_state(target)
        if state == "regular" and hash_file(target) == distribution["distribution_sha256"]:
            return {"path": DISTRIBUTION_PATH, "state": "noop", "sha256": distribution["distribution_sha256"]}
        return create_no_clobber(root, DISTRIBUTION_PATH, source)
    return replace_verified(root, DISTRIBUTION_PATH, source, prior_hash)


def _outcome_from_journal(journal: dict[str, Any]) -> str:
    return "unknown" if any(item.get("status") in {"unknown", "attempted"} for item in journal["paths"]) else "partial_success"


def _failure(
    plan: dict[str, Any],
    exc: Exception | None = None,
    *,
    journal: dict[str, Any] | None = None,
    applied: list[dict[str, Any]] | None = None,
    metadata_started: bool = False,
) -> dict[str, Any]:
    statuses = {entry["path"]: entry.get("status") for entry in (journal or {}).get("paths", [])}
    unknown = sorted(path for path, status in statuses.items() if status in {"unknown", "attempted"})
    not_attempted = sorted(
        item["path"]
        for item in plan.get("items", [])
        if item.get("action") in {"create", "replace", "delete"}
        and statuses.get(item["path"]) in {None, "planned"}
    )
    report = {
        **_copy_result(plan),
        "outcome": _outcome_from_journal(journal) if journal else "confirmed_failure",
        "writes_performed": bool(journal) or bool(applied) or metadata_started,
        "journal": JOURNAL_PATH if journal else None,
        "applied": applied or [],
        "unknown_paths": unknown,
        "not_attempted": not_attempted,
        "metadata_boundary": "unknown" if metadata_started else "not_started",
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
    journal: dict[str, Any] | None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    dist_result = _write_distribution_metadata(root, source, distribution, prior_distribution_hash)
    manifest["installed_at"] = now_utc()
    _write_manifest(root, manifest_bytes(manifest), previous_manifest)
    verified = verify_installed_files(root, manifest)
    bad = [record for record in verified if record["state"] != "verified"]
    if bad:
        raise DevflowError(INSTALL_RECOVERY_REQUIRED, "post-operation verification failed", {"paths": [x["path"] for x in bad]})
    if journal is not None:
        if _read_journal_bytes(root) != canonical_json_bytes(journal):
            raise DevflowError(INSTALL_RECOVERY_REQUIRED, "installation journal changed before completion", {})
        _journal_path(root).unlink()
    return dist_result, verified


def _existing_journal(root: Path) -> tuple[dict[str, Any] | None, DevflowError | None]:
    try:
        return _read_journal(root), None
    except DevflowError as exc:
        return None, exc


def _completed_entry_matches(root: Path, entry: dict[str, Any]) -> bool:
    path = safe_join(root, entry["path"])
    status = entry.get("status")
    state, _ = regular_file_state(path)
    if status in {"created_confirmed", "replaced_confirmed"}:
        return state == "regular" and hash_file(path) == entry.get("expected_sha256")
    if status == "deleted_confirmed":
        return state == "absent"
    return False


def _pre_state_matches(root: Path, item: dict[str, Any], entry: dict[str, Any]) -> bool:
    path = safe_join(root, item["path"])
    state, _ = regular_file_state(path)
    if entry.get("pre_state") == "absent":
        return state == "absent"
    expected = str(entry.get("pre_state", "")).split("owned_hash:", 1)
    if len(expected) != 2:
        return False
    return state == "regular" and hash_file(path) == expected[1]


def _distribution_metadata_matches_target(root: Path, plan: dict[str, Any]) -> bool:
    """True when the target digest already names the observed project-local inventory."""
    try:
        path = safe_join(root, DISTRIBUTION_PATH)
    except DevflowError:
        return False
    state, _ = regular_file_state(path)
    return state == "regular" and hash_file(path) == plan.get("distribution_sha256")


def _resume_plan(root: Path, plan: dict[str, Any], journal: dict[str, Any], operation: str) -> dict[str, Any]:
    """Validate a persisted journal and mark completed paths as skip."""
    if journal.get("operation") != operation:
        raise DevflowError(INSTALL_RECOVERY_REQUIRED, "journal belongs to a different operation", {})
    target = journal.get("target") or {}
    if (
        target.get("version") != plan.get("to_version", plan.get("version"))
        or target.get("source_commit") != plan.get("source_commit")
        or target.get("distribution_sha256") != plan.get("distribution_sha256")
    ):
        raise DevflowError(INSTALL_RECOVERY_REQUIRED, "journal target pin differs from the requested operation", {})
    current_manifest = _read_manifest_bytes(root)
    current_digest = sha256_bytes(current_manifest) if current_manifest else None
    if journal.get("previous_manifest_sha256") != current_digest:
        raise DevflowError(INSTALL_RECOVERY_REQUIRED, "journal previous-manifest digest no longer matches", {})
    entries = {entry["path"]: entry for entry in journal.get("paths", [])}
    all_items = {
        item["path"]: item
        for item in plan.get("items", [])
        if item.get("role") != "distribution_metadata"
    }
    if operation == "uninstall":
        for path, item in sorted(all_items.items()):
            if path in entries or item.get("action") != "delete":
                continue
            entry = {
                "path": path,
                "role": item["role"],
                "action": "delete",
                "pre_state": "owned_hash:%s" % item["sha256"],
                "expected_sha256": item["sha256"],
                "planned_at": now_utc(),
                "attempt_started_at": None,
                "completed_at": None,
                "observed_after": None,
                "status": "planned",
            }
            journal["paths"].append(entry)
            entries[path] = entry
    required = {
        path
        for path, item in all_items.items()
        if item.get("action") in {"create", "replace", "delete"} or path in entries
    }
    if set(entries) != required:
        raise DevflowError(INSTALL_RECOVERY_REQUIRED, "journal paths do not match the current plan", {})
    unresolved: list[dict[str, Any]] = []
    completed: set[str] = set()
    for path, entry in entries.items():
        item = all_items[path]
        if entry.get("role") != item.get("role"):
            raise DevflowError(INSTALL_RECOVERY_REQUIRED, "journal role does not match the plan", {"path": path})
        if entry.get("expected_sha256") != item.get("sha256"):
            raise DevflowError(INSTALL_RECOVERY_REQUIRED, "journal expected hash does not match the plan", {"path": path})
        if entry.get("status") in {"created_confirmed", "replaced_confirmed", "deleted_confirmed"}:
            if not _completed_entry_matches(root, entry):
                raise DevflowError(INSTALL_RECOVERY_REQUIRED, "completed journal entry no longer matches observed state", {"path": path})
            item["action"] = "skip"
            completed.add(path)
        elif entry.get("status") == "planned":
            if entry.get("action") != item.get("action"):
                raise DevflowError(INSTALL_RECOVERY_REQUIRED, "journal action does not match the plan", {"path": path})
            if not _pre_state_matches(root, item, entry):
                raise DevflowError(INSTALL_RECOVERY_REQUIRED, "planned journal entry pre-state no longer matches", {"path": path})
            unresolved.append(item)
        else:
            raise DevflowError(
                INSTALL_RECOVERY_REQUIRED,
                "journal entry is attempted or unknown; manual resolution required",
                {"path": path, "status": entry.get("status")},
            )
    remaining_conflicts = []
    for conflict in plan.get("conflicts", []):
        path = conflict.get("path")
        if path in completed:
            continue
        if operation == "install" and path == DISTRIBUTION_PATH and _distribution_metadata_matches_target(root, plan):
            # The journal proves this operation began at the same pin; the
            # observed inventory is byte-identical to what finalize will write.
            continue
        remaining_conflicts.append(conflict)
    plan["conflicts"] = remaining_conflicts
    if plan["conflicts"]:
        raise DevflowError(INSTALL_RECOVERY_REQUIRED, "unresolved conflicts remain for journal resume", {})
    plan["resumed_paths"] = sorted(completed)
    plan["pending_paths"] = sorted(item["path"] for item in unresolved)
    return plan


def _journal_only_completion(root: Path, operation: str, *, target: dict[str, Any] | None = None) -> dict[str, Any] | None:
    journal = _read_journal(root)
    if journal is None:
        return None
    if journal.get("operation") != operation:
        raise DevflowError(INSTALL_RECOVERY_REQUIRED, "journal belongs to a different operation", {})
    if target is not None and journal.get("target") != target:
        raise DevflowError(INSTALL_RECOVERY_REQUIRED, "journal target pin differs from the requested operation", {})
    for entry in journal["paths"]:
        if entry.get("status") not in {"created_confirmed", "replaced_confirmed", "deleted_confirmed"}:
            raise DevflowError(INSTALL_RECOVERY_REQUIRED, "journal has unfinished paths", {"path": entry.get("path")})
        if not _completed_entry_matches(root, entry):
            raise DevflowError(INSTALL_RECOVERY_REQUIRED, "journal completion no longer matches observed state", {"path": entry.get("path")})
    if _read_journal_bytes(root) != canonical_json_bytes(journal):
        raise DevflowError(INSTALL_RECOVERY_REQUIRED, "installation journal changed before completion", {})
    _journal_path(root).unlink()
    return {
        "operation": operation,
        "outcome": "confirmed_success",
        "writes_performed": True,
        "journal_cleared": True,
        "completed_paths": [entry["path"] for entry in journal["paths"]],
    }


def _target_pin(distribution: dict[str, Any]) -> dict[str, Any]:
    return {
        "version": distribution["version"],
        "source_commit": distribution["source_commit"],
        "distribution_sha256": distribution["distribution_sha256"],
    }


def apply_install(
    root: str | Path,
    source_root: str | Path,
    distribution: dict[str, Any],
    prior_manifest: dict[str, Any] | None = None,
    *,
    resume: bool = False,
) -> dict[str, Any]:
    project_root = Path(root).resolve(strict=True)
    source = Path(source_root).resolve(strict=True)
    previous_bytes = _read_manifest_bytes(project_root)
    plan = plan_install(project_root, distribution, prior_manifest)
    existing, journal_error = _existing_journal(project_root)
    if journal_error is not None:
        return _journal_refusal(plan, journal_error)
    pin = _target_pin(distribution)
    if resume and existing and existing.get("operation") == "install" and prior_manifest is not None and prior_manifest["kit"] == pin:
        verified = verify_installed_files(project_root, prior_manifest)
        if all(item["state"] == "verified" for item in verified):
            try:
                completed = _journal_only_completion(project_root, "install", target=pin)
            except DevflowError:
                completed = None
            if completed is not None:
                return {**_copy_result(plan), **completed}
    if existing:
        if not resume:
            return _journal_refusal(plan)
        try:
            plan = _resume_plan(project_root, plan, existing, "install")
        except DevflowError as exc:
            return _journal_refusal(plan, exc)
        journal = existing
    else:
        if plan.get("noop"):
            return {**_copy_result(plan), "outcome": "confirmed_success", "writes_performed": False, "applied": [], "noop": True}
        if plan["conflicts"]:
            return {**_copy_result(plan), "outcome": "confirmed_failure", "writes_performed": False, "applied": []}
        journal = _new_journal("install", plan, previous_bytes)
        if journal["paths"]:
            _write_journal(project_root, journal, create=True)
        else:
            journal = None
    applied: list[dict[str, Any]] = []
    metadata_started = False
    try:
        _execute_payload(project_root, source, plan, journal, applied)
        old_distribution_hash = None
        for record in prior_manifest["files"] if prior_manifest else []:
            if record["path"] == DISTRIBUTION_PATH:
                old_distribution_hash = record["sha256"]
                break
        metadata_started = True
        dist_result, verified = _finalize(
            project_root,
            source,
            distribution,
            plan["manifest_payload"],
            old_distribution_hash,
            previous_bytes,
            journal,
        )
        return {**_copy_result(plan), "outcome": "confirmed_success", "writes_performed": True, "applied": applied + [dist_result], "verified": verified}
    except Exception as exc:
        return _failure(plan, exc, journal=journal, applied=applied, metadata_started=metadata_started)


def apply_upgrade(
    root: str | Path,
    old_manifest: dict[str, Any],
    old_inventory: dict[str, Any],
    source_root: str | Path,
    new_distribution: dict[str, Any],
    *,
    resume: bool = False,
) -> dict[str, Any]:
    project_root = Path(root).resolve(strict=True)
    source = Path(source_root).resolve(strict=True)
    previous_bytes = _read_manifest_bytes(project_root)
    existing, journal_error = _existing_journal(project_root)
    pin = _target_pin(new_distribution)
    if resume and existing and existing.get("operation") == "upgrade" and old_manifest["kit"] == pin:
        try:
            validate_manifest(
                old_manifest,
                inventory=new_distribution["inventory"],
                distribution_digest=new_distribution["distribution_sha256"],
            )
            verified = verify_installed_files(project_root, old_manifest)
        except DevflowError:
            verified = []
        if verified and all(item["state"] == "verified" for item in verified):
            completed = _journal_only_completion(project_root, "upgrade", target=pin)
            if completed is not None:
                return completed
    plan = plan_upgrade(project_root, old_manifest, old_inventory, new_distribution)
    if journal_error is not None:
        return _journal_refusal(plan, journal_error)
    if existing:
        if not resume:
            return _journal_refusal(plan)
        try:
            plan = _resume_plan(project_root, plan, existing, "upgrade")
        except DevflowError as exc:
            return _journal_refusal(plan, exc)
        journal = existing
    else:
        if plan["conflicts"]:
            return {**_copy_result(plan), "outcome": "confirmed_failure", "writes_performed": False, "applied": []}
        journal = _new_journal("upgrade", plan, previous_bytes)
        if journal["paths"]:
            _write_journal(project_root, journal, create=True)
        else:
            journal = None
    applied: list[dict[str, Any]] = []
    metadata_started = False
    try:
        _execute_payload(project_root, source, plan, journal, applied)
        old_dist = next((r for r in old_manifest["files"] if r["path"] == DISTRIBUTION_PATH), None)
        metadata_started = True
        dist_result, verified = _finalize(
            project_root,
            source,
            new_distribution,
            plan["manifest_payload"],
            old_dist["sha256"] if old_dist else None,
            previous_bytes,
            journal,
        )
        return {**_copy_result(plan), "outcome": "confirmed_success", "writes_performed": True, "applied": applied + [dist_result], "verified": verified}
    except Exception as exc:
        return _failure(plan, exc, journal=journal, applied=applied, metadata_started=metadata_started)


def apply_uninstall_completed(root: str | Path, inventory: dict[str, Any]) -> dict[str, Any]:
    project_root = Path(root).resolve(strict=True)
    if safe_metadata_join(project_root, INSTALL_MANIFEST_PATH).exists() or safe_metadata_join(project_root, DISTRIBUTION_PATH).exists():
        raise DevflowError(INSTALL_RECOVERY_REQUIRED, "uninstall metadata is still present; reconciliation is incomplete", {})
    for record in inventory["files"]:
        if safe_join(project_root, record["path"]).exists():
            raise DevflowError(INSTALL_RECOVERY_REQUIRED, "uninstall payload is still present", {"path": record["path"]})
    completed = _journal_only_completion(
        project_root,
        "uninstall",
        target={
            "version": inventory["version"],
            "source_commit": inventory["source_commit"],
            "distribution_sha256": sha256_bytes(canonical_json_bytes(inventory)),
        },
    )
    if completed is None:
        raise DevflowError(INSTALL_RECOVERY_REQUIRED, "no uninstall journal to reconcile", {})
    return completed


def apply_uninstall(
    root: str | Path,
    manifest: dict[str, Any],
    inventory: dict[str, Any],
    *,
    resume: bool = False,
) -> dict[str, Any]:
    project_root = Path(root).resolve(strict=True)
    previous_bytes = _read_manifest_bytes(project_root)
    plan = plan_uninstall(project_root, manifest, inventory)
    existing, journal_error = _existing_journal(project_root)
    if journal_error is not None:
        return _journal_refusal(plan, journal_error)
    if existing:
        if not resume:
            return _journal_refusal(plan)
        try:
            plan = _resume_plan(project_root, plan, existing, "uninstall")
        except DevflowError as exc:
            return _journal_refusal(plan, exc)
        journal = existing
    else:
        journal = _new_journal("uninstall", plan, previous_bytes)
        if journal["paths"]:
            _write_journal(project_root, journal, create=True)
        else:
            journal = None
    applied: list[dict[str, Any]] = []
    metadata_started = False
    try:
        for item in plan["items"]:
            if item["action"] != "delete" or item["role"] == "distribution_metadata":
                continue
            previous = _read_journal_bytes(project_root)
            _mark_attempt(journal, item["path"])
            _write_journal(project_root, journal, create=False, expected_previous=previous)
            previous = _read_journal_bytes(project_root)
            result = unlink_verified(project_root, item["path"], item["sha256"])
            _mark_complete(journal, item["path"], result["state"], None)
            _write_journal(project_root, journal, create=False, expected_previous=previous)
            applied.append(result)
        if any(item["action"] == "preserve" for item in plan["items"]):
            return {
                **plan,
                "outcome": "partial_success",
                "writes_performed": bool(applied),
                "applied": applied,
                "journal": JOURNAL_PATH if journal is not None else None,
                "manifest_preserved": True,
                "directories_preserved": True,
            }
        remaining = [
            record["path"]
            for record in manifest["files"]
            if record["path"] != DISTRIBUTION_PATH
            and regular_file_state(safe_join(project_root, record["path"]))[0] != "absent"
        ]
        if remaining:
            raise DevflowError(INSTALL_RECOVERY_REQUIRED, "uninstall payload remains", {"paths": remaining[:20]})
        metadata_started = True
        metadata = next((r for r in manifest["files"] if r["path"] == DISTRIBUTION_PATH), None)
        if metadata:
            state, _ = regular_file_state(safe_join(project_root, DISTRIBUTION_PATH))
            if state == "regular":
                applied.append(unlink_verified(project_root, DISTRIBUTION_PATH, metadata["sha256"]))
            elif state == "absent":
                applied.append({"path": DISTRIBUTION_PATH, "state": "absent_confirmed"})
            else:
                raise DevflowError(INSTALL_CONFLICT, "distribution metadata is modified or unsafe", {"path": DISTRIBUTION_PATH})
        manifest_path = safe_metadata_join(project_root, INSTALL_MANIFEST_PATH)
        if previous_bytes is None or manifest_path.read_bytes() != previous_bytes:
            raise DevflowError(INSTALL_CONFLICT, "installation manifest changed during uninstall", {})
        manifest_path.unlink()
        applied.append({"path": INSTALL_MANIFEST_PATH, "state": "deleted_confirmed"})
        if journal is not None:
            if _read_journal_bytes(project_root) != canonical_json_bytes(journal):
                raise DevflowError(INSTALL_RECOVERY_REQUIRED, "installation journal changed before completion", {})
            _journal_path(project_root).unlink()
        return {**plan, "outcome": "confirmed_success", "writes_performed": True, "applied": applied, "directories_preserved": True}
    except Exception as exc:
        return _failure(plan, exc, journal=journal, applied=applied, metadata_started=metadata_started)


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
        try:
            path = safe_join(root, item["path"])
        except DevflowError:
            report.append({"path": item["path"], "status": item.get("status"), "observed_state": "unsafe_path", "observed_sha256": None})
            continue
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
