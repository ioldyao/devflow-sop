"""Read-only operation planning for install, upgrade, and uninstall."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .errors import INSTALL_INVENTORY_MISMATCH, DevflowError
from .installation_contract import (
    DISTRIBUTION_PATH,
    INSTALL_MANIFEST_PATH,
    canonical_json_bytes,
    sha256_bytes,
)
from .installation_fs import hash_file, regular_file_state, safe_join, safe_metadata_join
from .installation_manifest import manifest_from_distribution, validate_manifest


def _state(root: Path, relative: str, expected_hash: str | None, expected_size: int | None) -> tuple[str, str | None]:
    try:
        path = safe_join(root, relative)
    except DevflowError:
        return "unsafe_type", None
    state, info = regular_file_state(path)
    if state == "absent":
        return "absent", None
    if state == "unsafe_type":
        return "unsafe_type", None
    if state == "unknown":
        return "unknown", None
    if expected_size is not None and info is not None and info.st_size != expected_size:
        return "modified", None
    observed = hash_file(path)
    if expected_hash is not None and observed != expected_hash:
        return "modified", observed
    return "regular", observed


def _record_map(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {record["path"]: record for record in records}


def _prior_manifest_records(manifest: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return _record_map(manifest["files"])


def plan_install(
    root: str | Path,
    distribution: dict[str, Any],
    prior_manifest: dict[str, Any] | None,
) -> dict[str, Any]:
    project_root = Path(root)
    if prior_manifest is not None:
        validate_manifest(
            prior_manifest,
            inventory=distribution["inventory"],
            distribution_digest=distribution["distribution_sha256"],
        )
        if (
            prior_manifest["kit"]["version"] != distribution["version"]
            or prior_manifest["kit"]["source_commit"] != distribution["source_commit"]
            or prior_manifest["kit"]["distribution_sha256"] != distribution["distribution_sha256"]
        ):
            raise DevflowError(
                INSTALL_CONFLICT,
                "a different installed version requires an explicit upgrade",
                {"installed": prior_manifest["kit"], "requested": distribution["version"]},
            )
    manifest = manifest_from_distribution(distribution, installed_at="1970-01-01T00:00:00Z")
    prior = _prior_manifest_records(prior_manifest) if prior_manifest else {}
    items: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    for record in manifest["files"]:
        state, observed = _state(project_root, record["path"], record["sha256"], record["size"])
        old = prior.get(record["path"])
        item = {
            "path": record["path"],
            "role": record["role"],
            "sha256": record["sha256"],
            "size": record["size"],
            "state": state,
        }
        if old is not None:
            old_state, old_observed = _state(project_root, old["path"], old["sha256"], old["size"])
            if old_state != "regular":
                conflicts.append({**item, "reason": "prior owned file is missing, modified, or unsafe"})
                item["action"] = "conflict"
            elif old["sha256"] == record["sha256"] and old["size"] == record["size"]:
                item["action"] = "noop"
            else:
                item["action"] = "replace"
                item["expected_old_sha256"] = old["sha256"]
        elif state == "absent":
            item["action"] = "create"
        else:
            conflicts.append({**item, "reason": "destination exists without prior ownership"})
            item["action"] = "conflict"
        items.append(item)
    manifest_path = safe_metadata_join(project_root, INSTALL_MANIFEST_PATH)
    manifest_state, _ = regular_file_state(manifest_path)
    noop = prior_manifest is not None and all(item["action"] == "noop" for item in items)
    if noop:
        manifest_action = "noop"
    elif manifest_state == "absent":
        manifest_action = "create"
    elif prior_manifest is not None:
        manifest_action = "replace"
    else:
        manifest_action = "conflict"
        conflicts.append({"path": INSTALL_MANIFEST_PATH, "role": "manifest", "action": "conflict", "reason": "installation manifest exists without a valid prior baseline"})
    return {
        "operation": "install",
        "project_root": str(project_root),
        "version": distribution["version"],
        "source_commit": distribution["source_commit"],
        "distribution_sha256": distribution["distribution_sha256"],
        "items": items,
        "conflicts": conflicts,
        "manifest": {"path": INSTALL_MANIFEST_PATH, "action": manifest_action},
        "manifest_payload": manifest,
        "noop": noop,
        "outcome": "conflict" if conflicts else "ready",
    }


def _validate_prior(old_manifest: dict[str, Any], old_inventory: dict[str, Any]) -> None:
    digest = sha256_bytes(canonical_json_bytes(old_inventory))
    if old_manifest["kit"]["version"] != old_inventory["version"] or old_manifest["kit"]["source_commit"] != old_inventory["source_commit"]:
        raise DevflowError(INSTALL_INVENTORY_MISMATCH, "prior inventory does not match the manifest pin", {})
    if old_manifest["kit"]["distribution_sha256"] != digest:
        raise DevflowError(INSTALL_INVENTORY_MISMATCH, "prior inventory digest does not match the manifest", {})


def plan_upgrade(
    root: str | Path,
    old_manifest: dict[str, Any],
    old_inventory: dict[str, Any],
    new_distribution: dict[str, Any],
    *,
    baseline_scope: str = "unverified",
) -> dict[str, Any]:
    _validate_prior(old_manifest, old_inventory)
    project_root = Path(root)
    new_manifest = manifest_from_distribution(new_distribution, installed_at="1970-01-01T00:00:00Z")
    old = _prior_manifest_records(old_manifest)
    new = _record_map(new_manifest["files"])
    items: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    for path, record in sorted(new.items()):
        old_record = old.get(path)
        item = {"path": path, "role": record["role"], "sha256": record["sha256"], "size": record["size"]}
        if old_record is None:
            state, _ = _state(project_root, path, record["sha256"], record["size"])
            item["action"] = "create" if state == "absent" else "conflict"
            if item["action"] == "conflict":
                conflicts.append({**item, "reason": "new target exists without prior ownership"})
        else:
            old_state, _ = _state(project_root, path, old_record["sha256"], old_record["size"])
            if old_state != "regular":
                item["action"] = "conflict"
                conflicts.append({**item, "reason": "prior owned target is missing, modified, or unsafe"})
            elif old_record["sha256"] == record["sha256"] and old_record["size"] == record["size"]:
                item["action"] = "noop"
            else:
                item["action"] = "replace"
                item["expected_old_sha256"] = old_record["sha256"]
        items.append(item)
    for path, old_record in sorted(old.items()):
        if path in new:
            continue
        state, _ = _state(project_root, path, old_record["sha256"], old_record["size"])
        item = {"path": path, "role": old_record["role"], "sha256": old_record["sha256"], "size": old_record["size"]}
        if state == "regular":
            item["action"] = "delete"
        else:
            item["action"] = "conflict"
            conflicts.append({**item, "reason": "obsolete owned target is missing, modified, or unsafe"})
        items.append(item)
    items.sort(key=lambda item: item["path"])
    return {
        "operation": "upgrade",
        "project_root": str(project_root),
        "from_version": old_manifest["kit"]["version"],
        "to_version": new_distribution["version"],
        "source_commit": new_distribution["source_commit"],
        "distribution_sha256": new_distribution["distribution_sha256"],
        "baseline_scope": baseline_scope,
        "items": items,
        "conflicts": conflicts,
        "manifest": {"path": INSTALL_MANIFEST_PATH, "action": "replace"},
        "manifest_payload": new_manifest,
        "outcome": "conflict" if conflicts else "ready",
    }


def plan_uninstall(
    root: str | Path,
    manifest: dict[str, Any],
    inventory: dict[str, Any],
    *,
    baseline_scope: str = "unverified",
) -> dict[str, Any]:
    _validate_prior(manifest, inventory)
    project_root = Path(root)
    items: list[dict[str, Any]] = []
    preserved: list[dict[str, Any]] = []
    for record in manifest["files"]:
        state, _ = _state(project_root, record["path"], record["sha256"], record["size"])
        item = {"path": record["path"], "role": record["role"], "sha256": record["sha256"], "size": record["size"]}
        if state == "regular":
            item["action"] = "delete"
        elif state == "absent":
            item["action"] = "noop"
            preserved.append({**item, "reason": "already absent"})
        else:
            item["action"] = "preserve"
            preserved.append({**item, "reason": "modified or unsafe; not owned for deletion"})
        items.append(item)
    dirs = sorted({str(Path(item["path"]).parent.as_posix()) for item in items if item["action"] == "delete"})
    manifest_state, _ = regular_file_state(safe_metadata_join(project_root, INSTALL_MANIFEST_PATH))
    manifest_action = "delete" if not any(item["action"] == "preserve" for item in items) and manifest_state == "regular" else "preserve"
    return {
        "operation": "uninstall",
        "project_root": str(project_root),
        "version": manifest["kit"]["version"],
        "source_commit": manifest["kit"]["source_commit"],
        "distribution_sha256": manifest["kit"]["distribution_sha256"],
        "baseline_scope": baseline_scope,
        "items": items,
        "preserved": preserved,
        "directories": dirs,
        "manifest": {"path": INSTALL_MANIFEST_PATH, "action": manifest_action},
        "outcome": "ready" if not preserved else "partial",
    }

