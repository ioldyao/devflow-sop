"""Authorized checkpoint apply execution (Slice B).

The planner remains read-only. This module performs the explicit local/remote
and manifest-only writes after the plan and authorization checks pass.
"""

from __future__ import annotations

import copy
import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .checkpoint import build_checkpoint_plan
from .errors import (
    CAPABILITY_MISSING,
    CONFLICT,
    EVIDENCE_MISSING,
    GIT_SIDE_EFFECT,
    HANDOFF_CONFLICT,
    HANDOFF_PENDING,
    MANIFEST_MISSING,
    MANIFEST_PATH_UNKNOWN,
    OUTGOING_RANGE_UNAPPROVED,
    PATH_INVALID,
    POLICY_REFUSED,
    RECOVERY_ARTIFACTS_UNREACHABLE,
    RECOVERY_CONTEXT_INSUFFICIENT,
    REMOTE_HEAD_CHANGED,
    DevflowError,
)
from .gitfacts import (
    _run_git,
    discover_manifest_path,
    git_side_effects,
    index_paths,
    is_ancestor,
    last_commit_touching,
    local_head,
    object_type,
    path_at_commit,
    remote_head,
    remote_push_url,
    symbolic_branch,
    validate_repo_relative_path,
    worktree_root,
)
from .gitwrite import (
    assert_index_ready,
    commit_policy,
    commit_staged,
    push_explicit,
    stage_literals,
    verify_commit_scope,
    write_text_file,
)
from .manifest import validate_manifest_text
from .ownership import owner_status


@dataclass
class ApplyRequest:
    mode: str
    selected_paths: list[str] = field(default_factory=list)
    use_existing_head: bool = False
    checkpoint_sha: str | None = None
    manifest_path: str | None = None
    manifest_locator_path: str | None = None
    expected_remote_head: str | None = None
    expect_new_remote_branch: bool = False
    base_sha: str | None = None
    approved_outgoing_digest: str | None = None
    authorized_commit: bool = False
    authorized_push: bool = False
    authorized_tracker: bool = False
    handoff_authorized: bool = False
    authorized_owner_declaration: bool = False
    authorized_branch_exception: bool = False
    allow_git_side_effects: bool = False
    allow_local_remote: bool = False
    owner: dict[str, Any] | None = None
    documents: dict[str, Any] | None = None
    recovery: dict[str, Any] | None = None
    verification: dict[str, Any] | None = None
    review: dict[str, Any] | None = None
    handoff: dict[str, Any] | None = None
    code_message: str | None = None
    manifest_message: str | None = None
    actor: str | None = None
    agent: str | None = None
    session: str | None = None


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _json_text(data: dict[str, Any]) -> str:
    return json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def _read_worktree(repo: Path, path: str) -> bytes | None:
    candidate = repo.joinpath(*path.split("/"))
    if not candidate.exists():
        return None
    if candidate.is_symlink() or not candidate.is_file():
        raise DevflowError(PATH_INVALID, "manifest target is not a regular file", {"path": path})
    try:
        return candidate.read_bytes()
    except OSError as exc:
        raise DevflowError(CAPABILITY_MISSING, "manifest cannot be read", {"path": path}) from exc


def _read_head_path(repo: Path, head: str, path: str) -> bytes | None:
    resolved = path_at_commit(repo, head, path)
    if not resolved["path_resolves_at_sha"]:
        return None
    if not resolved.get("is_file"):
        raise DevflowError(PATH_INVALID, "HEAD path is not a regular file", {"path": path})
    return _run_git(repo, ["show", "%s:%s" % (head, path)]).stdout


def _validate_documents(repo: Path, documents: Any, source_sha: str) -> dict[str, Any]:
    if documents is None:
        return {}
    if not isinstance(documents, dict):
        raise DevflowError(PATH_INVALID, "documents must be an object", {})
    validated: dict[str, Any] = {}
    for name, entry in documents.items():
        if not isinstance(entry, dict):
            raise DevflowError(PATH_INVALID, "document entry must be an object", {"document": name})
        path = entry.get("path")
        sha = entry.get("sha")
        if not isinstance(path, str) or not isinstance(sha, str):
            raise DevflowError(PATH_INVALID, "document path and sha are required", {"document": name})
        validate_repo_relative_path(path)
        resolved = path_at_commit(repo, sha, path)
        if not resolved["path_resolves_at_sha"] or not resolved.get("is_file"):
            raise DevflowError(
                EVIDENCE_MISSING,
                "document path does not resolve to a regular file at its recorded SHA",
                {"document": name, "path": path, "sha": sha, "mode": resolved.get("mode")},
            )
        if not is_ancestor(repo, sha, source_sha):
            raise DevflowError(
                RECOVERY_ARTIFACTS_UNREACHABLE,
                "document revision is not reachable from the checkpoint/source commit",
                {"document": name, "path": path, "sha": sha, "source": source_sha},
            )
        validated[name] = {"path": path, "sha": sha}
    return validated


def _validate_evidence_revision(repo: Path, value: Any, source_sha: str, kind: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise DevflowError(PATH_INVALID, "%s evidence must be an object" % kind, {})
    sha = value.get("sha")
    if not isinstance(sha, str):
        raise DevflowError(PATH_INVALID, "%s evidence SHA is required" % kind, {})
    if object_type(repo, sha) != "commit" or not is_ancestor(repo, sha, source_sha):
        raise DevflowError(
            RECOVERY_ARTIFACTS_UNREACHABLE,
            "%s evidence revision is not reachable from the checkpoint/source commit" % kind,
            {"kind": kind, "sha": sha, "source": source_sha},
        )
    path = value.get("path")
    if path is not None:
        if not isinstance(path, str):
            raise DevflowError(PATH_INVALID, "%s evidence path must be a string" % kind, {})
        validate_repo_relative_path(path)
        resolved = path_at_commit(repo, sha, path)
        if not resolved["path_resolves_at_sha"] or not resolved.get("is_file"):
            raise DevflowError(
                EVIDENCE_MISSING,
                "%s evidence path is not a regular file at its recorded SHA" % kind,
                {"kind": kind, "path": path, "sha": sha},
            )
    return copy.deepcopy(value)


def _ensure_recovery(recovery: Any, existing: Any) -> dict[str, Any]:
    candidate = recovery if recovery is not None else existing
    if not isinstance(candidate, dict):
        raise DevflowError(RECOVERY_CONTEXT_INSUFFICIENT, "complete recovery summary is required", {})
    missing = sorted({"completed", "remaining", "blockers", "next"} - set(candidate))
    if missing:
        raise DevflowError(RECOVERY_CONTEXT_INSUFFICIENT, "recovery summary is incomplete", {"missing": missing})
    return copy.deepcopy(candidate)


def _assert_safe_target(repo: Path, path: str, *, kind: str) -> None:
    validate_repo_relative_path(path)
    parts = path.split("/")
    expected_name = "manifest.json" if kind == "manifest" else "manifest.path"
    if parts[-1] != expected_name:
        raise DevflowError(
            PATH_INVALID,
            "manifest and locator files must use the versioned file names",
            {"path": path, "expected_name": expected_name},
        )
    current = repo
    for part in parts[:-1]:
        current = current / part
        if current.is_symlink():
            raise DevflowError(PATH_INVALID, "manifest parent directory is a symlink", {"path": path})
        if current.exists() and not current.is_dir():
            raise DevflowError(PATH_INVALID, "manifest parent path is not a directory", {"path": path})


def _custom_manifest_paths(
    repo: Path,
    manifest_path: str,
    locator_path: str | None,
    docs_root: str,
    issue_number: int,
    head: str,
) -> tuple[list[str], str | None]:
    default_path = "%s/%d/manifest.json" % (docs_root.rstrip("/"), issue_number)
    canonical_locator = "%s/%d/manifest.path" % (docs_root.rstrip("/"), issue_number)
    if manifest_path == default_path:
        if locator_path and locator_path != canonical_locator:
            raise DevflowError(
                PATH_INVALID,
                "custom locator paths are not discoverable; use the canonical locator path",
                {"locator": locator_path, "canonical": canonical_locator},
            )
        if _read_head_path(repo, head, canonical_locator) is not None:
            raise DevflowError(
                CONFLICT,
                "a committed locator conflicts with the default manifest path",
                {"locator": canonical_locator},
            )
        if _read_worktree(repo, canonical_locator) is not None:
            raise DevflowError(
                CONFLICT,
                "a locator must not be added for the default manifest path",
                {"locator": canonical_locator},
            )
        worktree_manifest = _read_worktree(repo, manifest_path)
        head_manifest = _read_head_path(repo, head, manifest_path)
        if worktree_manifest is not None and head_manifest is None:
            raise DevflowError(
                CONFLICT,
                "an untracked manifest file already exists; refusing to overwrite it",
                {"path": manifest_path},
            )
        if worktree_manifest is not None and head_manifest is not None and worktree_manifest != head_manifest:
            raise DevflowError(
                CONFLICT,
                "manifest has uncommitted local changes; refusing to overwrite",
                {"path": manifest_path},
            )
        return [], None
    if locator_path and locator_path != canonical_locator:
        raise DevflowError(
            PATH_INVALID,
            "custom locator paths are not discoverable; use the canonical locator path",
            {"locator": locator_path, "canonical": canonical_locator},
        )
    locator = canonical_locator
    _assert_safe_target(repo, manifest_path, kind="manifest")
    _assert_safe_target(repo, locator, kind="locator")
    if manifest_path == locator:
        raise DevflowError(PATH_INVALID, "manifest and locator must be different files", {})
    worktree_locator = _read_worktree(repo, locator)
    head_locator = _read_head_path(repo, head, locator)
    if head_locator is not None:
        head_text = head_locator.decode("utf-8", errors="replace").strip()
        if head_text != manifest_path:
            raise DevflowError(
                CONFLICT,
                "committed manifest locator points to a different path",
                {"locator": locator, "existing": head_text, "requested": manifest_path},
            )
    if worktree_locator is not None and head_locator is None:
        raise DevflowError(
            CONFLICT,
            "an untracked manifest locator already exists; refusing to overwrite it",
            {"locator": locator},
        )
    if worktree_locator is not None and head_locator is not None and worktree_locator != head_locator:
        raise DevflowError(CONFLICT, "local manifest locator has uncommitted changes", {"locator": locator})
    worktree_manifest = _read_worktree(repo, manifest_path)
    head_manifest = _read_head_path(repo, head, manifest_path)
    if worktree_manifest is not None and head_manifest is None:
        raise DevflowError(
            CONFLICT,
            "an untracked manifest file already exists; refusing to overwrite it",
            {"path": manifest_path},
        )
    if worktree_manifest is not None and head_manifest is not None and worktree_manifest != head_manifest:
        raise DevflowError(
            CONFLICT,
            "manifest has uncommitted local changes; refusing to overwrite",
            {"path": manifest_path},
        )
    try:
        committed = discover_manifest_path(repo, head, docs_root, issue_number)
    except DevflowError as exc:
        if exc.code != MANIFEST_PATH_UNKNOWN:
            raise
        committed = None
    if committed and committed.get("path") not in {None, manifest_path}:
        raise DevflowError(
            CONFLICT,
            "a different committed manifest is already discoverable; refusing to relocate it",
            {"committed": committed.get("path"), "requested": manifest_path},
        )
    if head_manifest is not None and (not committed or committed.get("path") != manifest_path):
        raise DevflowError(
            CONFLICT,
            "the requested path already holds a committed file that is not the discoverable manifest",
            {"path": manifest_path},
        )
    return [locator], locator


def _owner_identity(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    return {key: value.get(key) for key in ("actor", "agent", "session") if value.get(key) is not None}


def _committed_manifest_state(
    *,
    repo: Path,
    head: str,
    manifest_path: str | None,
    locator_path: str | None,
    docs_root: str,
    issue_number: int,
    expected_identity: dict[str, Any],
) -> dict[str, Any]:
    canonical_locator = "%s/%d/manifest.path" % (docs_root.rstrip("/"), issue_number)
    if locator_path and locator_path != canonical_locator:
        raise DevflowError(
            PATH_INVALID,
            "custom locator paths are not discoverable; use the canonical locator path",
            {"locator": locator_path, "canonical": canonical_locator},
        )
    try:
        discovery = discover_manifest_path(repo, head, docs_root, issue_number)
    except DevflowError as exc:
        if exc.code not in {MANIFEST_PATH_UNKNOWN}:
            raise
        raise DevflowError(MANIFEST_MISSING, "push source commit has no discoverable manifest", {}) from exc
    discovered = discovery.get("path")
    if not discovered:
        raise DevflowError(MANIFEST_MISSING, "push source commit has no discoverable manifest", discovery)
    if discovery.get("historical"):
        raise DevflowError(
            MANIFEST_MISSING,
            "push source commit has no current manifest; only a historical manifest was found",
            discovery,
        )
    if manifest_path and manifest_path != discovered:
        raise DevflowError(
            CONFLICT,
            "requested manifest path does not match the committed locator/default discovery",
            {"requested": manifest_path, "discovered": discovered},
        )
    manifest_path = discovered
    default_manifest = "%s/%d/manifest.json" % (docs_root.rstrip("/"), issue_number)
    if manifest_path == default_manifest and path_at_commit(repo, head, canonical_locator)["path_resolves_at_sha"]:
        raise DevflowError(
            CONFLICT,
            "a committed locator conflicts with the default manifest path",
            {"locator": canonical_locator},
        )
    resolved = path_at_commit(repo, head, manifest_path)
    if not resolved["path_resolves_at_sha"] or not resolved.get("is_file"):
        raise DevflowError(
            MANIFEST_MISSING,
            "committed manifest is not a regular file at the push source",
            {"path": manifest_path, "mode": resolved.get("mode")},
        )
    raw = _run_git(repo, ["show", "%s:%s" % (head, manifest_path)]).stdout
    manifest, report = validate_manifest_text(raw, expected_identity=expected_identity)
    manifest_commit = last_commit_touching(repo, head, manifest_path) or head
    if not is_ancestor(repo, manifest_commit, head):
        raise DevflowError(
            MANIFEST_PATH_UNKNOWN,
            "committed manifest origin is not on the push source history",
            {"manifest_commit": manifest_commit, "source": head},
        )
    locator_checked = None
    if manifest_path != "%s/%d/manifest.json" % (docs_root.rstrip("/"), issue_number):
        locator = canonical_locator
        locator_entry = path_at_commit(repo, head, locator)
        if not locator_entry["path_resolves_at_sha"] or not locator_entry.get("is_file"):
            raise DevflowError(
                MANIFEST_MISSING,
                "custom manifest has no committed regular locator at the push source",
                {"locator": locator},
            )
        locator_raw = _run_git(repo, ["show", "%s:%s" % (head, locator)]).stdout
        if locator_raw.decode("utf-8", errors="replace").strip() != manifest_path:
            raise DevflowError(
                CONFLICT,
                "committed locator does not point to the committed manifest",
                {"locator": locator, "manifest": manifest_path},
            )
        locator_checked = locator
    worktree_manifest = _read_worktree(repo, manifest_path)
    if worktree_manifest is not None and worktree_manifest != raw:
        raise DevflowError(
            CONFLICT,
            "worktree manifest differs from the committed manifest; refusing to push an ambiguous source",
            {"path": manifest_path},
        )
    if locator_checked:
        committed_locator = _run_git(repo, ["show", "%s:%s" % (head, locator_checked)]).stdout
        worktree_locator = _read_worktree(repo, locator_checked)
        if worktree_locator is not None and worktree_locator != committed_locator:
            raise DevflowError(
                CONFLICT,
                "worktree locator differs from the committed locator",
                {"locator": locator_checked},
            )
    report["source_commit"] = head
    report["manifest_commit"] = manifest_commit
    report["locator"] = locator_checked
    return {"path": manifest_path, "manifest": manifest, "report": report, "manifest_commit": manifest_commit, "locator": locator_checked}


def _recovery_evidence(
    *,
    repo: Path,
    manifest: dict[str, Any] | None,
    source_sha: str,
    manifest_path: str | None,
    locator_path: str | None,
    docs_root: str,
    issue_number: int,
) -> dict[str, Any]:
    if not isinstance(manifest, dict):
        return {"all_reachable": False, "reason": "manifest_missing", "recovery_context_complete": False}
    recovery = manifest.get("recovery")
    recovery_complete = bool(
        isinstance(recovery, dict)
        and {"completed", "remaining", "blockers", "next"} <= set(recovery)
        and isinstance(recovery.get("completed"), list)
        and isinstance(recovery.get("remaining"), list)
        and isinstance(recovery.get("blockers"), list)
        and isinstance(recovery.get("next"), str)
        and recovery.get("next", "").strip()
    )
    default_path = "%s/%d/manifest.json" % (docs_root.rstrip("/"), issue_number)
    manifest_entry = path_at_commit(repo, source_sha, manifest_path) if manifest_path else {}
    manifest_ok = bool(
        manifest_entry.get("path_resolves_at_sha") and manifest_entry.get("is_file")
    )
    locator_ok = True
    if manifest_path and manifest_path != default_path:
        canonical = "%s/%d/manifest.path" % (docs_root.rstrip("/"), issue_number)
        locator_entry = path_at_commit(repo, source_sha, canonical)
        locator_ok = bool(locator_entry.get("path_resolves_at_sha") and locator_entry.get("is_file"))
        if locator_ok:
            text = _run_git(repo, ["show", "%s:%s" % (source_sha, canonical)]).stdout.decode(
                "utf-8", errors="replace"
            ).strip()
            locator_ok = text == manifest_path
    checkpoint_sha = (manifest.get("checkpoint") or {}).get("recorded_sha")
    checkpoint_ok = bool(
        isinstance(checkpoint_sha, str)
        and object_type(repo, checkpoint_sha) == "commit"
        and is_ancestor(repo, checkpoint_sha, source_sha)
    )

    def artifact(path: Any, sha: Any) -> dict[str, Any]:
        if not isinstance(path, str) or not isinstance(sha, str):
            return {"reachable": False, "reason": "invalid_reference"}
        entry = path_at_commit(repo, sha, path)
        reachable = bool(
            object_type(repo, sha) == "commit"
            and entry.get("path_resolves_at_sha")
            and entry.get("is_file")
            and is_ancestor(repo, sha, source_sha)
        )
        return {"path": path, "sha": sha, "reachable": reachable}

    documents = {
        name: artifact(entry.get("path") if isinstance(entry, dict) else None, entry.get("sha") if isinstance(entry, dict) else None)
        for name, entry in (manifest.get("documents") or {}).items()
    }
    verification = manifest.get("verification")
    review = manifest.get("review")
    verification_state = None
    if isinstance(verification, dict):
        verification_state = artifact(verification.get("path"), verification.get("sha"))
        if verification_state.get("reason") == "invalid_reference" and isinstance(verification.get("sha"), str):
            verification_state = {
                "sha": verification.get("sha"),
                "reachable": object_type(repo, verification["sha"]) == "commit"
                and is_ancestor(repo, verification["sha"], source_sha),
            }
    review_state = None
    if isinstance(review, dict):
        review_state = artifact(review.get("path"), review.get("sha"))
        if review_state.get("reason") == "invalid_reference" and isinstance(review.get("sha"), str):
            review_state = {
                "sha": review.get("sha"),
                "reachable": object_type(repo, review["sha"]) == "commit"
                and is_ancestor(repo, review["sha"], source_sha),
            }
    all_reachable = bool(
        manifest_ok
        and locator_ok
        and checkpoint_ok
        and all(item.get("reachable") for item in documents.values())
        and (verification_state is None or verification_state.get("reachable"))
        and (review_state is None or review_state.get("reachable"))
    )
    return {
        "all_reachable": all_reachable,
        "recovery_context_complete": recovery_complete,
        "manifest": {"path": manifest_path, "reachable": manifest_ok},
        "locator": {"path": locator_path, "required": bool(manifest_path and manifest_path != default_path), "reachable": locator_ok},
        "checkpoint": {"sha": checkpoint_sha, "reachable": checkpoint_ok},
        "documents": documents,
        "verification": verification_state,
        "review": review_state,
        "source": source_sha,
    }


def _build_manifest(
    *,
    repo: Path,
    existing: dict[str, Any],
    expected_identity: dict[str, Any],
    branch: str,
    base_branch: str,
    base_sha: str,
    checkpoint_sha: str,
    request: ApplyRequest,
    authenticated_actor: str | None,
    owner_preflight: dict[str, Any],
) -> dict[str, Any]:
    data = copy.deepcopy(existing)
    data["schema"] = "devflow.task-manifest/v1"
    data["task"] = {
        "repository_id": expected_identity["repository_id"],
        "repository_full_name": expected_identity["repository_full_name"],
        "issue_number": expected_identity["issue_number"],
        "issue_node_id": expected_identity["issue_node_id"],
    }
    now = _now()
    existing_owner = existing.get("owner") if isinstance(existing.get("owner"), dict) else {}
    requested_owner = request.owner
    if requested_owner is not None and not isinstance(requested_owner, dict):
        raise DevflowError(PATH_INVALID, "owner declaration must be an object", {})
    existing_handoff = existing.get("handoff") if isinstance(existing.get("handoff"), dict) else {}
    if request.handoff is not None:
        if not existing_handoff:
            raise DevflowError(
                HANDOFF_CONFLICT,
                "a handoff record cannot be injected without a committed pending manifest handoff",
                {},
            )
        if request.handoff != existing_handoff:
            raise DevflowError(
                HANDOFF_CONFLICT,
                "requested handoff does not match the validated manifest handoff",
                {},
            )
    handoff = copy.deepcopy(existing_handoff)
    pending = bool(handoff) and handoff.get("state") == "accept_pending_persistence"
    if pending:
        if not request.handoff_authorized or not owner_preflight.get("can_continue_without_handoff"):
            raise DevflowError(HANDOFF_PENDING, "pending handoff persistence is not authorized", owner_preflight)
        if owner_preflight.get("state") != "HANDOFF_PENDING_PERSISTENCE":
            raise DevflowError(HANDOFF_CONFLICT, "handoff preflight did not validate this transition", owner_preflight)
        owner = {
            "actor": handoff.get("to_actor"),
            "agent": handoff.get("to_agent"),
            "session": handoff.get("to_session"),
            "claimed_at": now,
        }
        owner = {key: value for key, value in owner.items() if value is not None}
        handoff["state"] = "persisted"
        handoff["resolved_at"] = now
    else:
        if existing_owner:
            if requested_owner is not None:
                requested_identity = _owner_identity(requested_owner)
                if requested_identity != _owner_identity(existing_owner):
                    raise DevflowError(
                        CONFLICT,
                        "ordinary checkpoints cannot replace an existing owner; use an authorized handoff/takeover",
                        {"manifest_owner": _owner_identity(existing_owner), "requested_owner": requested_identity},
                    )
            owner = copy.deepcopy(existing_owner)
        else:
            if not authenticated_actor:
                raise DevflowError(CONFLICT, "authenticated actor is required to create a manifest owner", {})
            if requested_owner is not None and requested_owner.get("actor") != authenticated_actor:
                raise DevflowError(
                    CONFLICT,
                    "first owner declaration must match the authenticated actor",
                    {"authenticated_actor": authenticated_actor},
                )
            if not request.authorized_owner_declaration:
                raise DevflowError(
                    CONFLICT,
                    "first owner declaration requires explicit authorization",
                    {},
                )
            assignees = owner_preflight.get("issue_assignees") or []
            if len(assignees) > 1 or (assignees and assignees != [authenticated_actor]):
                raise DevflowError(
                    CONFLICT,
                    "first owner declaration conflicts with the existing Issue assignee",
                    {"authenticated_actor": authenticated_actor, "assignees": assignees},
                )
            owner = copy.deepcopy(requested_owner) if requested_owner is not None else {}
            owner["actor"] = authenticated_actor
            owner.setdefault("claimed_at", now)
            if request.agent:
                owner.setdefault("agent", request.agent)
            if request.session:
                owner.setdefault("session", request.session)
    owner.setdefault("claimed_at", now)
    data["owner"] = owner
    data["checkpoint"] = {
        "branch": branch,
        "base": base_branch,
        "base_sha": base_sha,
        "recorded_sha": checkpoint_sha,
        "verified_at": now,
    }
    documents = request.documents if request.documents is not None else existing.get("documents")
    if documents:
        data["documents"] = _validate_documents(repo, documents, checkpoint_sha)
    elif "documents" in data and not data["documents"]:
        data.pop("documents", None)
    data["recovery"] = _ensure_recovery(request.recovery, existing.get("recovery"))
    for key, value in (("verification", request.verification), ("review", request.review)):
        if value is not None:
            data[key] = _validate_evidence_revision(repo, value, checkpoint_sha, key)
    if handoff:
        data["handoff"] = handoff
    else:
        data.pop("handoff", None)
    return data


def _noop_plan(**kwargs: Any) -> dict[str, Any]:
    return build_checkpoint_plan(**kwargs)


def _actual_push_head(root: Path, remote: str, branch: str) -> str | None:
    """Read the HEAD of the actual push target, not a merely similar fetch URL."""
    return remote_head(root, remote_push_url(root, remote), branch)


def _write_and_commit_manifest(
    *,
    root: Path,
    manifest_path: str,
    locator_paths: list[str],
    manifest_text: str,
    request: ApplyRequest,
    issue_number: int,
) -> str:
    for path in locator_paths:
        existing_locator = _read_worktree(root, path)
        if existing_locator is not None and existing_locator.decode("utf-8", errors="replace").strip() != manifest_path:
            raise DevflowError(CONFLICT, "locator points to a different manifest", {"locator": path})
    try:
        write_text_file(root, manifest_path, manifest_text)
    except (DevflowError, OSError) as exc:
        detail = {"manifest_written": False, "manifest_commit": None, "partial": False}
        if isinstance(exc, DevflowError):
            exc.detail = {**exc.detail, **detail}
            raise
        raise DevflowError(
            CAPABILITY_MISSING,
            "manifest write failed",
            {**detail, "error_class": type(exc).__name__},
        ) from exc
    manifest_written = True
    try:
        for path in locator_paths:
            write_text_file(root, path, manifest_path + "\n")
    except (DevflowError, OSError) as exc:
        detail = {
            "manifest_written": manifest_written,
            "manifest_commit": None,
            "partial": False,
        }
        if isinstance(exc, DevflowError):
            exc.detail = {**exc.detail, **detail}
            raise
        raise DevflowError(
            CAPABILITY_MISSING,
            "manifest locator write failed",
            {**detail, "error_class": type(exc).__name__},
        ) from exc
    manifest_commit_paths = [manifest_path, *locator_paths]
    manifest_commit = None
    try:
        assert_index_ready(root, manifest_commit_paths, allow_empty=False)
        stage_literals(root, manifest_commit_paths)
        assert_index_ready(root, manifest_commit_paths, allow_empty=False)
        if not index_paths(root):
            # Idempotent manifest-only persistence: the committed tree already
            # matches; do not create an empty/duplicate commit.
            return local_head(root)
        manifest_commit = commit_staged(
            root,
            request.manifest_message or "checkpoint manifest: issue %s" % issue_number,
        )
        verify_commit_scope(root, manifest_commit, manifest_commit_paths)
    except DevflowError as exc:
        exc.detail = {
            **exc.detail,
            "manifest_written": True,
            "manifest_commit": manifest_commit,
            "partial": manifest_commit is not None,
        }
        raise
    return manifest_commit


def apply_checkpoint(
    *,
    repo: str | Path,
    config: dict[str, Any],
    issue: dict[str, Any],
    expected_identity: dict[str, Any],
    remote: str,
    request: ApplyRequest,
) -> dict[str, Any]:
    root = Path(repo).resolve()
    worktree_root(root)
    mode = request.mode
    if mode not in {"local", "remote", "manifest_only", "push"}:
        raise DevflowError(PATH_INVALID, "unknown checkpoint apply mode", {"mode": mode})
    if request.authorized_push and mode not in {"remote", "manifest_only", "push"}:
        raise DevflowError(PATH_INVALID, "push authorization requires remote, manifest-only, or push mode", {})
    if mode == "manifest_only" and request.selected_paths:
        raise DevflowError(PATH_INVALID, "manifest-only mode cannot select code paths", {})
    if mode == "push":
        if request.selected_paths or request.use_existing_head or request.checkpoint_sha:
            raise DevflowError(PATH_INVALID, "push mode cannot create a checkpoint", {})
        if not request.authorized_push or not request.approved_outgoing_digest:
            raise DevflowError(PATH_INVALID, "push mode requires push authorization and approved digest", {})
        if request.expected_remote_head is None and not request.expect_new_remote_branch:
            raise DevflowError(PATH_INVALID, "push mode requires expected remote head or explicit new-branch intent", {})
    else:
        if not request.authorized_commit:
            raise DevflowError(POLICY_REFUSED, "checkpoint apply requires explicit commit authorization", {})
        if mode != "manifest_only" and not request.selected_paths and not request.use_existing_head:
            raise DevflowError(PATH_INVALID, "checkpoint apply requires selected paths or an existing HEAD", {})
        if request.use_existing_head and request.selected_paths:
            raise DevflowError(PATH_INVALID, "existing-HEAD mode cannot also select paths", {})
        if request.authorized_push and request.expected_remote_head is None and not request.expect_new_remote_branch:
            raise DevflowError(PATH_INVALID, "push apply requires an explicit expected remote head or new-branch intent", {})
        policy = commit_policy(root)
        if not policy["respected"]:
            raise DevflowError(
                GIT_SIDE_EFFECT,
                "repository hooks or commit signing are configured; checkpoint authorization does not bypass them",
                policy,
            )

    side_effects = git_side_effects(root, request.selected_paths)
    if not side_effects["clean"] and not request.allow_git_side_effects:
        raise DevflowError(
            GIT_SIDE_EFFECT,
            "configured Git filters/diff helpers/attributes could change checkpoint content",
            side_effects,
        )
    try:
        plan = _noop_plan(
            repo=root,
            config=config,
            issue=issue,
            expected_identity=expected_identity,
            remote=remote,
            selected_paths=[] if mode == "push" else request.selected_paths,
            manifest_path=request.manifest_path,
            expected_remote_head=request.expected_remote_head,
            base_sha=request.base_sha,
            approved_outgoing_digest=(
                request.approved_outgoing_digest if mode == "push" else None
            ),
            authorized_commit=request.authorized_commit or mode == "push",
            authorized_push=request.authorized_push,
            authorized_tracker=request.authorized_tracker,
            authorized_branch_exception=request.authorized_branch_exception,
            handoff_authorized=request.handoff_authorized,
            authorized_owner_declaration=request.authorized_owner_declaration,
            allow_empty_selected=mode in {"manifest_only", "push"} or request.use_existing_head,
            actor=request.actor,
            agent=request.agent,
            session=request.session,
            allow_local_remote=request.allow_local_remote,
        )
    except DevflowError as exc:
        if mode != "push":
            raise
        current_branch = symbolic_branch(root)
        try:
            observed = _actual_push_head(root, remote, current_branch) if current_branch else None
        except DevflowError:
            observed = None
        return _report(
            request,
            {"remote": {"name": remote}},
            outcome="confirmed_failure",
            steps=[{"step": "preflight", "state": "failed", "code": exc.code}],
            checkpoint_sha=local_head(root),
            manifest_commit=None,
            durable_boundary="local",
            actual_post_push_head=observed,
            error=exc,
        )
    branch = plan["branch"]
    base_branch = plan["base"]["branch"]
    base_sha = plan["base"]["sha"]
    manifest_path = plan["manifest"]["path"]
    head_before = plan["local_head"]
    owner_preflight = plan["owner"]
    if owner_preflight.get("handoff_remote_state") in {"local_only", "unknown"} and mode != "push":
        raise DevflowError(
            HANDOFF_PENDING,
            "persisted handoff is not confirmed on the remote; only an authorized push may continue",
            {"handoff_remote_state": owner_preflight.get("handoff_remote_state"), "mode": mode},
        )
    if owner_preflight.get("state") == "HANDOFF_PENDING_PERSISTENCE":
        if mode != "manifest_only":
            raise DevflowError(
                HANDOFF_PENDING,
                "an accepted handoff can only be persisted in manifest-only mode",
                {"mode": mode, "owner": owner_preflight},
            )
        if request.selected_paths or request.use_existing_head or request.checkpoint_sha:
            raise DevflowError(
                HANDOFF_PENDING,
                "pending handoff persistence cannot include code staging or a new checkpoint",
                {},
            )
    docs_root = (config.get("docs") or {}).get("root", "docs/devflow/tasks")
    if mode != "push":
        manifest_side_effects = git_side_effects(root, [manifest_path])
        if not manifest_side_effects["clean"] and not request.allow_git_side_effects:
            raise DevflowError(
                GIT_SIDE_EFFECT,
                "manifest path has Git filters/diff helpers/attributes that could change content",
                manifest_side_effects,
            )

    if mode == "push":
        try:
            committed = _committed_manifest_state(
                repo=root,
                head=head_before,
                manifest_path=request.manifest_path,
                locator_path=request.manifest_locator_path,
                docs_root=docs_root,
                issue_number=issue["number"],
                expected_identity=expected_identity,
            )
        except DevflowError as exc:
            current_branch = symbolic_branch(root)
            try:
                observed = _actual_push_head(root, remote, current_branch) if current_branch else None
            except DevflowError:
                observed = None
            return _report(
                request,
                plan,
                outcome="confirmed_failure",
                steps=[{"step": "manifest_preflight", "state": "failed", "code": exc.code}],
                checkpoint_sha=local_head(root),
                manifest_commit=None,
                push_source=head_before,
                durable_boundary="local",
                actual_post_push_head=observed,
                error=exc,
            )
        committed_manifest = committed["manifest"]
        manifest_commit = committed["manifest_commit"]
        recorded_sha = committed_manifest["checkpoint"]["recorded_sha"]
        manifest_side_effects = git_side_effects(root, [committed["path"]])
        if not manifest_side_effects["clean"] and not request.allow_git_side_effects:
            raise DevflowError(
                GIT_SIDE_EFFECT,
                "committed manifest path has Git filters/diff helpers/attributes",
                manifest_side_effects,
            )
        observed = _actual_push_head(root, remote, branch)
        if observed != request.expected_remote_head:
            return _report(
                request,
                plan,
                outcome="confirmed_failure",
                steps=[{"step": "pre_push_read", "state": "failed", "code": REMOTE_HEAD_CHANGED}],
                checkpoint_sha=recorded_sha,
                manifest_commit=manifest_commit,
                push_source=head_before,
                durable_boundary="local",
                actual_post_push_head=observed,
                error=DevflowError(
                    REMOTE_HEAD_CHANGED,
                    "remote head changed before push",
                    {"expected": request.expected_remote_head, "observed": observed},
                ),
            )
        try:
            push_result = push_explicit(root, remote, head_before, branch)
        except DevflowError as exc:
            try:
                observed_after = _actual_push_head(root, remote, branch)
            except DevflowError:
                observed_after = None
            target_confirmed = observed_after == head_before
            recovery = None
            if target_confirmed:
                recovery = _recovery_evidence(
                    repo=root,
                    manifest=committed_manifest,
                    source_sha=head_before,
                    manifest_path=committed["path"],
                    locator_path=committed["locator"],
                    docs_root=docs_root,
                    issue_number=issue["number"],
                )
            return _report(
                request,
                plan,
                outcome=(
                    "confirmed_failure"
                    if exc.code in {GIT_SIDE_EFFECT, PATH_INVALID, "IDENTITY_MISMATCH"}
                    else "unknown"
                ),
                steps=[{"step": "push", "state": "exception", "code": exc.code}],
                checkpoint_sha=recorded_sha,
                manifest_commit=manifest_commit,
                push_source=head_before,
                durable_boundary="remote" if target_confirmed else "local",
                push_result={
                    "status": "push_unknown",
                    "source": head_before,
                    "error_class": exc.code,
                    "command_result": "unknown",
                    "target_confirmed": target_confirmed,
                },
                actual_post_push_head=observed_after,
                recovery_evidence=recovery,
                manifest=committed_manifest,
                error=exc,
            )
        try:
            actual_post_push_head = _actual_push_head(root, remote, branch)
        except DevflowError as exc:
            push_result["target_confirmed"] = None
            push_result["command_result"] = (
                "succeeded" if push_result["status"] == "push_command_succeeded" else "unknown"
            )
            return _report(
                request,
                plan,
                outcome="unknown",
                steps=[{"step": "push", "state": push_result["status"], "detail": push_result.get("error_class")},
                       {"step": "post_push_read", "state": "failed", "code": exc.code}],
                checkpoint_sha=recorded_sha,
                manifest_commit=manifest_commit,
                push_source=head_before,
                durable_boundary="local",
                push_result=push_result,
                actual_post_push_head=None,
                error=exc,
            )
        if actual_post_push_head == head_before:
            outcome = "confirmed_success"
            boundary = "remote"
        elif push_result["status"] == "push_rejected":
            outcome = "confirmed_failure"
            boundary = "local"
        else:
            outcome = "unknown"
            boundary = "local"
        push_result["target_confirmed"] = actual_post_push_head == head_before
        push_result["command_result"] = (
            "succeeded" if push_result["status"] == "push_command_succeeded" else "unknown"
        )
        recovery = _recovery_evidence(
            repo=root,
            manifest=committed_manifest,
            source_sha=head_before,
            manifest_path=committed["path"],
            locator_path=committed["locator"],
            docs_root=docs_root,
            issue_number=issue["number"],
        )
        return _report(
            request,
            plan,
            outcome=outcome,
            steps=[{"step": "push", "state": push_result["status"], "detail": push_result["error_class"]},
                   {"step": "manifest_preflight", "state": "confirmed", "manifest_commit": manifest_commit}],
            checkpoint_sha=recorded_sha,
            manifest_commit=manifest_commit,
            push_source=head_before,
            durable_boundary=boundary,
            push_result=push_result,
            actual_post_push_head=actual_post_push_head,
            recovery_evidence=recovery,
            manifest=committed_manifest,
        )

    # Refuse to overwrite uncommitted manifest work.
    existing_bytes = _read_worktree(root, manifest_path)
    head_bytes = _read_head_path(root, head_before, manifest_path)
    if existing_bytes is not None and head_bytes is not None and existing_bytes != head_bytes:
        raise DevflowError(
            CONFLICT,
            "manifest has uncommitted local changes; refusing to overwrite",
            {"path": manifest_path},
        )
    existing: dict[str, Any] = {}
    if existing_bytes is not None:
        existing, _ = validate_manifest_text(existing_bytes, expected_identity=expected_identity)

    steps: list[dict[str, Any]] = []
    checkpoint_sha = head_before
    code_commit = None
    if mode != "manifest_only" and not request.use_existing_head:
        if not plan["dirty_selected"] and not plan["index"].get("selected_staged"):
            checkpoint_sha = head_before
            steps.append({"step": "existing_head", "state": "confirmed", "commit": checkpoint_sha})
        else:
            try:
                assert_index_ready(root, request.selected_paths)
                stage_literals(root, request.selected_paths)
                steps.append({"step": "stage", "state": "confirmed", "paths": sorted(request.selected_paths)})
                assert_index_ready(root, request.selected_paths)
                code_commit = commit_staged(root, request.code_message or "checkpoint: issue %s" % issue["number"])
                checkpoint_sha = code_commit
                verify_commit_scope(root, code_commit, request.selected_paths)
                steps.append({"step": "code_commit", "state": "confirmed", "commit": code_commit})
            except DevflowError as exc:
                steps.append({"step": "code_commit", "state": "failed", "code": exc.code, "commit": code_commit})
                return _report(
                    request,
                    plan,
                    outcome="partial_success" if code_commit else "confirmed_failure",
                    steps=steps,
                    checkpoint_sha=checkpoint_sha if code_commit else head_before,
                    manifest_commit=None,
                    push_source=None,
                    durable_boundary="code_only" if code_commit else "none",
                    error=exc,
                )
    elif request.use_existing_head:
        if request.checkpoint_sha and request.checkpoint_sha != head_before:
            raise DevflowError(CONFLICT, "existing-HEAD checkpoint must equal the current HEAD", {})
        checkpoint_sha = head_before
        steps.append({"step": "existing_head", "state": "confirmed", "commit": checkpoint_sha})
    else:
        recorded = (existing.get("checkpoint") or {}).get("recorded_sha")
        if request.checkpoint_sha:
            checkpoint_sha = request.checkpoint_sha
        elif recorded:
            checkpoint_sha = recorded
        else:
            raise DevflowError(MANIFEST_MISSING, "manifest-only mode requires an existing recorded checkpoint", {})
        if object_type(root, checkpoint_sha) != "commit" or not is_ancestor(root, checkpoint_sha, head_before):
            raise DevflowError(CONFLICT, "manifest-only checkpoint SHA is not on the current history", {})
        steps.append({"step": "manifest_only_preflight", "state": "confirmed", "checkpoint": checkpoint_sha})

    try:
        manifest_data = _build_manifest(
            repo=root,
            existing=existing,
            expected_identity=expected_identity,
            branch=branch,
            base_branch=base_branch,
            base_sha=(
                (existing.get("checkpoint") or {}).get("base_sha") or base_sha
                if mode == "manifest_only"
                else base_sha
            ),
            checkpoint_sha=checkpoint_sha,
            request=request,
            authenticated_actor=request.actor,
            owner_preflight=owner_preflight,
        )
        manifest_text = _json_text(manifest_data)
        validate_manifest_text(manifest_text, expected_identity=expected_identity)
        locator_paths, locator_path = _custom_manifest_paths(
            root,
            manifest_path,
            request.manifest_locator_path,
            docs_root,
            issue["number"],
            head_before,
        )
        manifest_commit = _write_and_commit_manifest(
            root=root,
            manifest_path=manifest_path,
            locator_paths=locator_paths,
            manifest_text=manifest_text,
            request=request,
            issue_number=issue["number"],
        )
    except DevflowError as exc:
        committed_manifest = exc.detail.get("manifest_commit")
        manifest_written = bool(exc.detail.get("manifest_written"))
        steps.append(
            {
                "step": "manifest_commit",
                "state": "failed",
                "code": exc.code,
                "manifest_written": manifest_written,
                "commit": committed_manifest,
            }
        )
        if committed_manifest:
            boundary = "local"
        elif code_commit:
            boundary = "code_only"
        else:
            boundary = "none"
        return _report(
            request,
            plan,
            outcome="partial_success" if (code_commit or committed_manifest) else "confirmed_failure",
            steps=steps,
            checkpoint_sha=checkpoint_sha,
            manifest_commit=committed_manifest,
            push_source=None,
            durable_boundary=boundary,
            error=exc,
        )
    steps.append({"step": "manifest_commit", "state": "confirmed", "commit": manifest_commit})

    push_result = None
    actual_post_push_head = None
    durable_boundary = "local"
    if request.authorized_push:
        try:
            observed = _actual_push_head(root, remote, branch)
        except DevflowError as exc:
            return _report(
                request,
                plan,
                outcome="partial_success",
                steps=steps + [{"step": "pre_push_read", "state": "failed", "code": exc.code}],
                checkpoint_sha=checkpoint_sha,
                manifest_commit=manifest_commit,
                push_source=manifest_commit,
                durable_boundary="local",
                actual_post_push_head=None,
                error=exc,
            )
        if observed != request.expected_remote_head:
            return _report(
                request,
                plan,
                outcome="partial_success",
                steps=steps + [{"step": "pre_push_read", "state": "failed", "code": REMOTE_HEAD_CHANGED}],
                checkpoint_sha=checkpoint_sha,
                manifest_commit=manifest_commit,
                push_source=manifest_commit,
                durable_boundary="local",
                actual_post_push_head=observed,
                error=DevflowError(
                    REMOTE_HEAD_CHANGED,
                    "remote head changed before push",
                    {"expected": request.expected_remote_head, "observed": observed},
                ),
            )
        try:
            after_plan = build_checkpoint_plan(
                repo=root,
                config=config,
                issue=issue,
                expected_identity=expected_identity,
                remote=remote,
                selected_paths=[],
                manifest_path=manifest_path,
                expected_remote_head=request.expected_remote_head,
                base_sha=base_sha,
                approved_outgoing_digest=request.approved_outgoing_digest,
                authorized_commit=True,
                authorized_push=True,
                authorized_tracker=request.authorized_tracker,
                authorized_branch_exception=request.authorized_branch_exception,
                handoff_authorized=request.handoff_authorized,
                allow_empty_selected=True,
                actor=request.actor,
                agent=request.agent,
                session=request.session,
                allow_local_remote=request.allow_local_remote,
                authorized_owner_declaration=request.authorized_owner_declaration,
            )
        except DevflowError as exc:
            return _report(
                request,
                plan,
                outcome="partial_success",
                steps=steps + [{"step": "push_preflight", "state": "failed", "code": exc.code}],
                checkpoint_sha=checkpoint_sha,
                manifest_commit=manifest_commit,
                push_source=manifest_commit,
                durable_boundary="local",
                actual_post_push_head=observed,
                error=exc,
            )
        if not after_plan["outgoing"]["approved"]:
            error = DevflowError(
                OUTGOING_RANGE_UNAPPROVED,
                "outgoing push range digest was not approved",
                {
                    "digest": after_plan["outgoing"]["push"]["digest"],
                    "expected_remote_head": request.expected_remote_head,
                },
            )
            return _report(
                request,
                plan,
                outcome="partial_success",
                steps=steps + [{"step": "approve_push_range", "state": "required", "digest": error.detail["digest"]}],
                checkpoint_sha=checkpoint_sha,
                manifest_commit=manifest_commit,
                push_source=manifest_commit,
                durable_boundary="local",
                actual_post_push_head=observed,
                error=error,
            )
        try:
            push_result = push_explicit(root, remote, manifest_commit, branch)
        except DevflowError as exc:
            try:
                observed_after = _actual_push_head(root, remote, branch)
            except DevflowError:
                observed_after = None
            target_confirmed = observed_after == manifest_commit
            recovery = None
            if target_confirmed:
                recovery = _recovery_evidence(
                    repo=root,
                    manifest=manifest_data,
                    source_sha=manifest_commit,
                    manifest_path=manifest_path,
                    locator_path=locator_path,
                    docs_root=docs_root,
                    issue_number=issue["number"],
                )
            return _report(
                request,
                plan,
                outcome=(
                    "confirmed_failure"
                    if exc.code in {GIT_SIDE_EFFECT, PATH_INVALID, "IDENTITY_MISMATCH"}
                    else "unknown"
                ),
                steps=steps + [{"step": "push", "state": "exception", "code": exc.code}],
                checkpoint_sha=checkpoint_sha,
                manifest_commit=manifest_commit,
                push_source=manifest_commit,
                durable_boundary="remote" if target_confirmed else "local",
                push_result={
                    "status": "push_unknown",
                    "source": manifest_commit,
                    "error_class": exc.code,
                    "command_result": "unknown",
                    "target_confirmed": target_confirmed,
                },
                actual_post_push_head=observed_after,
                recovery_evidence=recovery,
                manifest=manifest_data,
                error=exc,
            )
        steps.append({"step": "push", "state": push_result["status"], "detail": push_result["error_class"]})
        try:
            actual_post_push_head = _actual_push_head(root, remote, branch)
        except DevflowError as exc:
            push_result["target_confirmed"] = None
            push_result["command_result"] = (
                "succeeded" if push_result["status"] == "push_command_succeeded" else "unknown"
            )
            return _report(
                request,
                plan,
                outcome="unknown",
                steps=steps + [{"step": "post_push_read", "state": "failed", "code": exc.code}],
                checkpoint_sha=checkpoint_sha,
                manifest_commit=manifest_commit,
                push_source=manifest_commit,
                durable_boundary="local",
                push_result=push_result,
                actual_post_push_head=None,
                error=exc,
            )
        push_result["target_confirmed"] = actual_post_push_head == manifest_commit
        push_result["command_result"] = (
            "succeeded" if push_result["status"] == "push_command_succeeded" else "unknown"
        )
        if actual_post_push_head == manifest_commit:
            durable_boundary = "remote"
        elif push_result["status"] == "push_rejected":
            return _report(
                request,
                plan,
                outcome="confirmed_failure",
                steps=steps,
                checkpoint_sha=checkpoint_sha,
                manifest_commit=manifest_commit,
                push_source=manifest_commit,
                durable_boundary="local",
                push_result=push_result,
                actual_post_push_head=actual_post_push_head,
            )
        else:
            return _report(
                request,
                plan,
                outcome="unknown",
                steps=steps,
                checkpoint_sha=checkpoint_sha,
                manifest_commit=manifest_commit,
                push_source=manifest_commit,
                durable_boundary="local",
                push_result=push_result,
                actual_post_push_head=actual_post_push_head,
            )

    recovery = _recovery_evidence(
        repo=root,
        manifest=manifest_data,
        source_sha=manifest_commit,
        manifest_path=manifest_path,
        locator_path=locator_path,
        docs_root=docs_root,
        issue_number=issue["number"],
    )
    return _report(
        request,
        plan,
        outcome="confirmed_success",
        steps=steps,
        checkpoint_sha=checkpoint_sha,
        manifest_commit=manifest_commit,
        push_source=manifest_commit if request.authorized_push else None,
        durable_boundary=durable_boundary,
        push_result=push_result,
        actual_post_push_head=actual_post_push_head,
        recovery_evidence=recovery,
        manifest=manifest_data,
    )


def _report(
    request: ApplyRequest,
    plan: dict[str, Any],
    *,
    outcome: str,
    steps: list[dict[str, Any]],
    checkpoint_sha: str,
    manifest_commit: str | None,
    durable_boundary: str,
    push_source: str | None = None,
    push_result: dict[str, Any] | None = None,
    actual_post_push_head: str | None = None,
    recovery_evidence: dict[str, Any] | None = None,
    manifest: dict[str, Any] | None = None,
    error: DevflowError | None = None,
) -> dict[str, Any]:
    remote_durable = durable_boundary == "remote"
    artifacts_reachable = bool(recovery_evidence and recovery_evidence.get("all_reachable"))
    recovery_context_complete = bool(
        recovery_evidence and recovery_evidence.get("recovery_context_complete")
    )
    blockers: list[str] = []
    if remote_durable and not artifacts_reachable:
        blockers.append(RECOVERY_ARTIFACTS_UNREACHABLE)
    if remote_durable and not recovery_context_complete:
        blockers.append("RECOVERY_CONTEXT_INSUFFICIENT")
    handoff = None
    if isinstance(manifest, dict) and isinstance(manifest.get("handoff"), dict):
        handoff_state = manifest["handoff"].get("state")
        persistence = "not_persisted"
        if handoff_state == "persisted":
            if remote_durable:
                persistence = "remote_confirmed"
            elif outcome == "unknown":
                persistence = "unknown"
            else:
                persistence = "local_only"
        handoff = {
            "state": handoff_state,
            "persistence": persistence,
            "complete": persistence == "remote_confirmed",
        }
    return {
        "ok": outcome != "confirmed_failure",
        "mode": "checkpoint_apply",
        "requested_mode": request.mode,
        "outcome": outcome,
        "steps": steps,
        "checkpoint_sha": checkpoint_sha,
        "recorded_checkpoint_sha": checkpoint_sha,
        "manifest_commit": manifest_commit,
        "push_source": push_source,
        "actual_remote_head": actual_post_push_head,
        "durable_boundary": durable_boundary,
        "remote": {
            "name": plan["remote"]["name"],
            "expected_remote_head": request.expected_remote_head,
            "actual_post_push_head": actual_post_push_head,
            "state": (
                "remote_confirmed"
                if remote_durable
                else ("unknown_after_attempt" if outcome == "unknown" else "not_confirmed")
            ),
            "push": push_result,
            "cas_claimed": False,
            "residual_race": "pre_push_read_to_push",
        },
        "tracker": {
            "state": "not_attempted",
            "authorized": request.authorized_tracker,
        },
        "owner": copy.deepcopy(manifest.get("owner")) if isinstance(manifest, dict) and isinstance(manifest.get("owner"), dict) else None,
        "handoff": handoff,
        "hooks": {
            "state": "respected_or_refused",
            "signing": "respected_or_refused",
            "bypass_flags_used": False,
        },
        "recovery_artifacts": recovery_evidence,
        "writes": {
            "index": any(step["step"] == "stage" and step.get("state") == "confirmed" for step in steps),
            "commit": any(
                step["step"] in {"code_commit", "manifest_commit"} and bool(step.get("commit"))
                for step in steps
            ) or bool(manifest_commit),
            "push": remote_durable,
            "tracker": False,
        },
        "attempted": [step["step"] for step in steps],
        "not_attempted": ["tracker"],
        "unknown": outcome == "unknown",
        "blockers": blockers,
        "error": error.to_dict() if error else None,
        "claims": {
            "remote_checkpoint_durable": remote_durable,
            "recovery_artifacts_reachable": artifacts_reachable,
            "recovery_context_complete": recovery_context_complete,
            "remote_recovery": bool(
                remote_durable and artifacts_reachable and recovery_context_complete
            ),
            "engineering_acceptance": False,
            "done": False,
        },
    }
