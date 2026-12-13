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
    MANIFEST_MISSING,
    OUTGOING_RANGE_UNAPPROVED,
    PATH_INVALID,
    POLICY_REFUSED,
    RECOVERY_CONTEXT_INSUFFICIENT,
    REMOTE_HEAD_CHANGED,
    DevflowError,
)
from .gitfacts import (
    _run_git,
    git_side_effects,
    is_ancestor,
    local_head,
    object_type,
    path_at_commit,
    remote_head,
    symbolic_branch,
    validate_repo_relative_path,
    worktree_root,
)
from .gitwrite import (
    assert_index_ready,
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


def _validate_documents(repo: Path, documents: Any) -> dict[str, Any]:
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
        validated[name] = {"path": path, "sha": sha}
    return validated


def _ensure_recovery(recovery: Any, existing: Any) -> dict[str, Any]:
    candidate = recovery if recovery is not None else existing
    if not isinstance(candidate, dict):
        raise DevflowError(RECOVERY_CONTEXT_INSUFFICIENT, "complete recovery summary is required", {})
    missing = sorted({"completed", "remaining", "blockers", "next"} - set(candidate))
    if missing:
        raise DevflowError(RECOVERY_CONTEXT_INSUFFICIENT, "recovery summary is incomplete", {"missing": missing})
    return copy.deepcopy(candidate)


def _custom_manifest_paths(
    repo: Path,
    manifest_path: str,
    locator_path: str | None,
    docs_root: str,
    issue_number: int,
    head: str,
) -> tuple[list[str], str | None]:
    default_path = "%s/%d/manifest.json" % (docs_root.rstrip("/"), issue_number)
    if manifest_path == default_path:
        if locator_path and _read_worktree(repo, locator_path) is not None:
            raise DevflowError(
                CONFLICT,
                "a locator must not be added for the default manifest path",
                {"locator": locator_path},
            )
        return [], None
    locator = locator_path or ("%s/%d/manifest.path" % (docs_root.rstrip("/"), issue_number))
    validate_repo_relative_path(locator)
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
    if worktree_locator is not None and head_locator is not None and worktree_locator != head_locator:
        raise DevflowError(CONFLICT, "local manifest locator has uncommitted changes", {"locator": locator})
    if worktree_locator is not None:
        text = worktree_locator.decode("utf-8", errors="replace").strip()
        if text != manifest_path:
            raise DevflowError(
                CONFLICT,
                "existing manifest locator points to a different path",
                {"locator": locator, "existing": text, "requested": manifest_path},
            )
    return [locator], locator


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
    owner = copy.deepcopy(request.owner or existing.get("owner") or {})
    if not owner:
        if not authenticated_actor:
            raise DevflowError(CONFLICT, "authenticated actor is required to create a manifest owner", {})
        owner = {
            "actor": authenticated_actor,
            "claimed_at": now,
        }
        if request.agent:
            owner["agent"] = request.agent
        if request.session:
            owner["session"] = request.session
    owner.setdefault("claimed_at", now)
    handoff = copy.deepcopy(request.handoff or existing.get("handoff") or {})
    if handoff:
        pending = handoff.get("state") == "accept_pending_persistence"
        if pending and request.handoff_authorized and request.actor == handoff.get("to_actor"):
            owner = {
                "actor": handoff.get("to_actor"),
                "agent": handoff.get("to_agent"),
                "session": handoff.get("to_session"),
                "claimed_at": now,
            }
            owner = {key: value for key, value in owner.items() if value is not None}
            handoff["state"] = "persisted"
            handoff["resolved_at"] = now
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
        data["documents"] = _validate_documents(repo, documents)
    elif "documents" in data and not data["documents"]:
        data.pop("documents", None)
    data["recovery"] = _ensure_recovery(request.recovery, existing.get("recovery"))
    for key, value in (("verification", request.verification), ("review", request.review)):
        if value is not None:
            data[key] = copy.deepcopy(value)
    if handoff:
        data["handoff"] = handoff
    else:
        data.pop("handoff", None)
    return data


def _noop_plan(**kwargs: Any) -> dict[str, Any]:
    return build_checkpoint_plan(**kwargs)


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
    write_text_file(root, manifest_path, manifest_text)
    for path in locator_paths:
        write_text_file(root, path, manifest_path + "\n")
    manifest_commit_paths = [manifest_path, *locator_paths]
    assert_index_ready(root, manifest_commit_paths, allow_empty=False)
    stage_literals(root, manifest_commit_paths)
    assert_index_ready(root, manifest_commit_paths, allow_empty=False)
    manifest_commit = commit_staged(
        root,
        request.manifest_message or "checkpoint manifest: issue %s" % issue_number,
    )
    verify_commit_scope(root, manifest_commit, manifest_commit_paths)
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
            observed = remote_head(root, remote, current_branch) if current_branch else None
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
    docs_root = (config.get("docs") or {}).get("root", "docs/devflow/tasks")
    manifest_side_effects = git_side_effects(root, [manifest_path])
    if not manifest_side_effects["clean"] and not request.allow_git_side_effects:
        raise DevflowError(
            GIT_SIDE_EFFECT,
            "manifest path has Git filters/diff helpers/attributes that could change content",
            manifest_side_effects,
        )

    if mode == "push":
        if not plan["manifest"].get("present"):
            return _report(
                request,
                plan,
                outcome="confirmed_failure",
                steps=[{"step": "preflight", "state": "failed", "code": MANIFEST_MISSING}],
                checkpoint_sha=plan["local_head"],
                manifest_commit=None,
                durable_boundary="local",
                actual_post_push_head=None,
                error=DevflowError(MANIFEST_MISSING, "push mode requires a committed manifest", {}),
            )
        observed = remote_head(root, remote, branch)
        if observed != request.expected_remote_head:
            return _report(
                request,
                plan,
                outcome="confirmed_failure",
                steps=[{"step": "pre_push_read", "state": "failed", "code": REMOTE_HEAD_CHANGED}],
                checkpoint_sha=head_before,
                manifest_commit=head_before,
                durable_boundary="local",
                actual_post_push_head=observed,
                error=DevflowError(
                    REMOTE_HEAD_CHANGED,
                    "remote head changed before push",
                    {"expected": request.expected_remote_head, "observed": observed},
                ),
            )
        push_result = push_explicit(root, remote, head_before, branch)
        actual_post_push_head = remote_head(root, remote, branch)
        if actual_post_push_head == head_before:
            outcome = "confirmed_success"
            boundary = "remote"
        elif push_result["status"] == "push_rejected":
            outcome = "confirmed_failure"
            boundary = "local"
        else:
            outcome = "unknown"
            boundary = "local"
        return _report(
            request,
            plan,
            outcome=outcome,
            steps=[{"step": "push", "state": push_result["status"], "detail": push_result["error_class"]}],
            checkpoint_sha=head_before,
            manifest_commit=head_before,
            durable_boundary=boundary,
            push_result=push_result,
            actual_post_push_head=actual_post_push_head,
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
            assert_index_ready(root, request.selected_paths)
            stage_literals(root, request.selected_paths)
            assert_index_ready(root, request.selected_paths)
            code_commit = commit_staged(root, request.code_message or "checkpoint: issue %s" % issue["number"])
            verify_commit_scope(root, code_commit, request.selected_paths)
            checkpoint_sha = code_commit
            steps.append({"step": "code_commit", "state": "confirmed", "commit": code_commit})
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
        )
        manifest_text = _json_text(manifest_data)
        validate_manifest_text(manifest_text, expected_identity=expected_identity)
        locator_paths, _locator = _custom_manifest_paths(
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
        steps.append({"step": "manifest_commit", "state": "failed", "code": exc.code})
        return _report(
            request,
            plan,
            outcome="partial_success" if code_commit else "confirmed_failure",
            steps=steps,
            checkpoint_sha=checkpoint_sha,
            manifest_commit=None,
            durable_boundary="code_only" if code_commit else "none",
            error=exc,
        )
    steps.append({"step": "manifest_commit", "state": "confirmed", "commit": manifest_commit})

    push_result = None
    actual_post_push_head = None
    durable_boundary = "local"
    if request.authorized_push:
        observed = remote_head(root, remote, branch)
        if observed != request.expected_remote_head:
            return _report(
                request,
                plan,
                outcome="partial_success",
                steps=steps + [{"step": "pre_push_read", "state": "failed", "code": REMOTE_HEAD_CHANGED}],
                checkpoint_sha=checkpoint_sha,
                manifest_commit=manifest_commit,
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
            )
        except DevflowError as exc:
            return _report(
                request,
                plan,
                outcome="partial_success",
                steps=steps + [{"step": "push_preflight", "state": "failed", "code": exc.code}],
                checkpoint_sha=checkpoint_sha,
                manifest_commit=manifest_commit,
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
                durable_boundary="local",
                actual_post_push_head=observed,
                error=error,
            )
        push_result = push_explicit(root, remote, manifest_commit, branch)
        steps.append({"step": "push", "state": push_result["status"], "detail": push_result["error_class"]})
        actual_post_push_head = remote_head(root, remote, branch)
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
                durable_boundary="local",
                push_result=push_result,
                actual_post_push_head=actual_post_push_head,
            )

    return _report(
        request,
        plan,
        outcome="confirmed_success",
        steps=steps,
        checkpoint_sha=checkpoint_sha,
        manifest_commit=manifest_commit,
        durable_boundary=durable_boundary,
        push_result=push_result,
        actual_post_push_head=actual_post_push_head,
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
    push_result: dict[str, Any] | None = None,
    actual_post_push_head: str | None = None,
    error: DevflowError | None = None,
) -> dict[str, Any]:
    return {
        "ok": outcome != "confirmed_failure",
        "mode": "checkpoint_apply",
        "requested_mode": request.mode,
        "outcome": outcome,
        "steps": steps,
        "checkpoint_sha": checkpoint_sha,
        "manifest_commit": manifest_commit,
        "durable_boundary": durable_boundary,
        "remote": {
            "name": plan["remote"]["name"],
            "expected_remote_head": request.expected_remote_head,
            "actual_post_push_head": actual_post_push_head,
            "push": push_result,
            "cas_claimed": False,
            "residual_race": "pre_push_read_to_push",
        },
        "tracker": {
            "state": "not_attempted",
            "authorized": request.authorized_tracker,
        },
        "hooks": {"state": "disabled_by_checkpoint_commit", "signing": "disabled"},
        "writes": {
            "commit": any(
                step["step"] in {"code_commit", "manifest_commit"} and step.get("state") == "confirmed"
                for step in steps
            ),
            "push": durable_boundary == "remote",
            "tracker": False,
        },
        "error": error.to_dict() if error else None,
        "claims": {
            "remote_recovery": durable_boundary == "remote",
            "engineering_acceptance": False,
            "done": False,
        },
    }
