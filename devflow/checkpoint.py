"""Read-only checkpoint preflight and plan construction (Slice A).

No commit, push, fetch, or tracker write is performed here. The plan records
enough evidence for a later, separately authorized Slice B executor; it does
not itself create or move any Git ref.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Sequence
from urllib.parse import urlparse

from .errors import (
    CAPABILITY_MISSING,
    CONFLICT,
    IDENTITY_MISMATCH,
    INDEX_CONFLICT,
    MANIFEST_MISSING,
    MANIFEST_PATH_UNKNOWN,
    OUTGOING_RANGE_UNAPPROVED,
    PATH_INVALID,
    DevflowError,
)
from .gitfacts import (
    _run_git,
    assert_task_branch,
    commit_paths,
    discover_manifest_path,
    expected_remote_head_matches,
    is_ancestor,
    local_head,
    object_type,
    outgoing_commits,
    path_at_commit,
    remote_head,
    remote_urls,
    staged_path_conflicts,
    status_porcelain,
    symbolic_branch,
    validate_repo_relative_path,
    validate_selected_files,
    verify_remote_identity,
    worktree_root,
)
from .manifest import validate_manifest_text
from .ownership import owner_status
from .redact import redact_text

SENSITIVE_FILE_NAMES = {
    ".env", ".env.local", ".npmrc", ".pypirc", "credentials", "id_rsa",
    "id_ed25519", "secrets.json", "token.json",
}
MAX_SCAN_BYTES = 2 * 1024 * 1024
OWNER_BLOCKING_STATES = {
    "OWNER_CONFLICT", "HANDOFF_REQUIRED", "HANDOFF_CONFLICT", "SESSION_CHANGED",
}


def _scan_paths_for_sensitive_files(repo: str | Path, paths: Sequence[str]) -> list[str]:
    root = Path(repo).resolve()
    found: list[str] = []
    for value in paths:
        candidate = root.joinpath(*value.split("/"))
        lowered_parts = [part.casefold() for part in candidate.parts]
        if candidate.name.casefold() in SENSITIVE_FILE_NAMES:
            found.append(value)
            continue
        if candidate.name.startswith(".env.") or any(
            part in {".ssh", ".aws", ".gnupg"} for part in lowered_parts
        ):
            found.append(value)
            continue
        if candidate.is_file():
            try:
                raw = candidate.read_bytes()
            except OSError:
                found.append(value)
                continue
            if len(raw) > MAX_SCAN_BYTES:
                found.append(value)
                continue
            text = raw.decode("utf-8", errors="ignore")
            if redact_text(text) != text:
                found.append(value)
    return found


def _read_manifest(
    repo: str | Path,
    path: str,
    expected_identity: dict[str, Any],
) -> dict[str, Any]:
    local = Path(repo).resolve().joinpath(*path.split("/"))
    if not local.is_file():
        return {
            "present": False,
            "state": MANIFEST_MISSING,
            "errors": [{"code": MANIFEST_MISSING, "path": path}],
        }
    try:
        raw = local.read_bytes()
    except OSError as exc:
        raise DevflowError(CAPABILITY_MISSING, "manifest cannot be read", {"path": path}) from exc
    manifest, report = validate_manifest_text(raw, expected_identity=expected_identity)
    report["state"] = "valid"
    report["present"] = True
    report["body"] = manifest
    return report


def _discover_or_propose(
    root: Path,
    head: str,
    docs_root: str,
    issue_number: int,
    explicit_manifest: str | None,
) -> dict[str, Any]:
    default_path = "%s/%d/manifest.json" % (docs_root.rstrip("/"), issue_number)
    locator_path = "%s/%d/manifest.path" % (docs_root.rstrip("/"), issue_number)
    try:
        discovery = discover_manifest_path(
            root,
            head,
            docs_root,
            issue_number,
            explicit_manifest=explicit_manifest,
        )
    except DevflowError as exc:
        if explicit_manifest or exc.code != MANIFEST_PATH_UNKNOWN:
            raise
        # A missing manifest is expected for the first checkpoint. A committed
        # but malformed locator is not: fail closed instead of falling back.
        if path_at_commit(root, head, locator_path)["path_resolves_at_sha"]:
            raise
        return {
            "path": default_path,
            "source": "proposed_default",
            "commit": head,
            "historical": False,
            "proposed": True,
        }
    if discovery.get("path") is None:
        raise DevflowError(
            MANIFEST_MISSING,
            "manifest discovery was ambiguous or exhausted its bounded history",
            discovery,
        )
    discovery["proposed"] = False
    return discovery


def _resolve_base_sha(
    root: Path,
    remote: str,
    base_branch: str,
    explicit_base_sha: str | None,
) -> tuple[str, str]:
    remote_base = remote_head(root, remote, base_branch)
    if remote_base is None:
        raise DevflowError(
            CAPABILITY_MISSING,
            "configured integration branch is not present on the remote",
            {"remote": remote, "branch": base_branch},
        )
    if object_type(root, remote_base) != "commit":
        raise DevflowError(
            CAPABILITY_MISSING,
            "base branch tip is not a locally available commit; a separately authorized fetch is required",
            {"remote": remote, "branch": base_branch, "base_sha": remote_base},
        )
    if explicit_base_sha is not None:
        if not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", explicit_base_sha):
            raise DevflowError(
                CAPABILITY_MISSING,
                "explicit base SHA must be a full object ID",
                {"base_sha": explicit_base_sha},
            )
        if object_type(root, explicit_base_sha) != "commit":
            raise DevflowError(
                CAPABILITY_MISSING,
                "explicit base SHA is not a locally available commit",
                {"base_sha": explicit_base_sha},
            )
        if not is_ancestor(root, explicit_base_sha, remote_base):
            raise DevflowError(
                CONFLICT,
                "explicit base SHA is not on the observed integration branch history",
                {"base_sha": explicit_base_sha, "integration_head": remote_base},
            )
        return explicit_base_sha, "explicit"
    return remote_base, "remote_integration_branch"


def _commit_evidence(root: Path, commits: Sequence[str]) -> dict[str, Any]:
    paths: dict[str, list[dict[str, str]]] = {}
    for commit in commits:
        paths[commit] = commit_paths(root, commit)
    payload = json.dumps({"commits": list(commits), "paths": paths}, sort_keys=True, separators=(",", ":"))
    return {
        "count": len(commits),
        "commits": list(commits),
        "paths": paths,
        "digest": hashlib.sha256(payload.encode("utf-8")).hexdigest(),
    }


def _outgoing_evidence(
    root: Path,
    base_sha: str,
    head: str,
    remote_task_head: str | None,
) -> dict[str, Any]:
    history = outgoing_commits(root, base_sha, head)
    history_evidence = _commit_evidence(root, history)
    if remote_task_head is None:
        already_pushed: list[str] = []
        push_commits = history
        push_base = base_sha
    else:
        if not is_ancestor(root, remote_task_head, head):
            raise DevflowError(
                CONFLICT,
                "remote task head is not an ancestor of local HEAD",
                {"remote_task_head": remote_task_head, "local_head": head},
            )
        if not is_ancestor(root, base_sha, remote_task_head):
            raise DevflowError(
                CONFLICT,
                "remote task head is not on the configured base history",
                {"base_sha": base_sha, "remote_task_head": remote_task_head},
            )
        already_pushed = outgoing_commits(root, base_sha, remote_task_head)
        push_commits = outgoing_commits(root, remote_task_head, head)
        push_base = remote_task_head
    push_evidence = _commit_evidence(root, push_commits)
    already_evidence = _commit_evidence(root, already_pushed)
    return {
        "history": history_evidence,
        "push": {**push_evidence, "base": push_base},
        "already_pushed": already_evidence,
        "authorization_required": bool(push_commits),
    }


def _remote_handoff_state(
    root: Path,
    observed_head: str | None,
    manifest_path: str,
    expected_identity: dict[str, Any],
    expected_handoff: dict[str, Any],
) -> str:
    """Check the handoff state in the manifest actually present on the remote.

    The local HEAD may have advanced with later code checkpoints; comparing the
    whole local HEAD to the remote would falsely mark a previously confirmed
    handoff as local-only. The remote task ref's own manifest is authoritative
    for this containment question, but it must contain the same handoff record,
    not merely any persisted handoff (otherwise a later local-only handoff
    would be mistaken for the previously pushed one).
    """
    if not observed_head:
        return "unknown"
    entry = path_at_commit(root, observed_head, manifest_path)
    if not entry["path_resolves_at_sha"] or not entry.get("is_file"):
        return "local_only"
    try:
        raw = _run_git(root, ["show", "%s:%s" % (observed_head, manifest_path)]).stdout
        manifest, _report = validate_manifest_text(raw, expected_identity=expected_identity)
    except DevflowError:
        return "unknown"
    handoff = manifest.get("handoff") if isinstance(manifest.get("handoff"), dict) else {}
    if handoff.get("state") == "persisted" and handoff == expected_handoff:
        return "confirmed"
    return "local_only"


def _local_target_path(url: str) -> Path | None:
    parsed = urlparse(url)
    if parsed.scheme == "file":
        return Path(parsed.path).resolve()
    if parsed.scheme == "" and (url.startswith(("/", "./", "../", "."))):
        return Path(url).resolve()
    return None


def _assert_same_read_write_target(
    fetch_identity: dict[str, Any],
    push_identity: dict[str, Any],
    fetch_urls: list[str],
    push_urls: list[str],
) -> dict[str, Any]:
    """The read target used for remote HEAD must be the write target.

    Same GitHub repository with different auth protocols is allowed. Local
    remotes are compared by resolved filesystem path. Ambiguous or different
    targets are refused rather than using one repository's HEAD as evidence for
    another repository's push.
    """
    if len(fetch_urls) != 1 or len(push_urls) != 1:
        raise DevflowError(
            IDENTITY_MISMATCH,
            "fetch and push targets must each be unambiguous",
            {"fetch_urls": fetch_urls, "push_urls": push_urls},
        )
    if fetch_identity.get("identity_verified") and push_identity.get("identity_verified"):
        if fetch_identity.get("full_name", "").casefold() != push_identity.get("full_name", "").casefold():
            raise DevflowError(
                IDENTITY_MISMATCH,
                "fetch and push remotes resolve to different repositories",
                {"fetch": fetch_identity.get("full_name"), "push": push_identity.get("full_name")},
            )
        return {"same_target": True, "kind": "github", "identity": push_identity.get("full_name")}
    fetch_path = _local_target_path(fetch_urls[0])
    push_path = _local_target_path(push_urls[0])
    if fetch_path is None or push_path is None:
        raise DevflowError(
            IDENTITY_MISMATCH,
            "fetch/push target identity cannot be verified for remote HEAD evidence",
            {"fetch": fetch_identity.get("kind"), "push": push_identity.get("kind")},
        )
    if fetch_path != push_path:
        raise DevflowError(
            IDENTITY_MISMATCH,
            "fetch and push local remotes are different repositories",
            {"fetch": str(fetch_path), "push": str(push_path)},
        )
    return {"same_target": True, "kind": "local", "identity": str(push_path)}


def build_checkpoint_plan(
    *,
    repo: str | Path,
    config: dict[str, Any],
    issue: dict[str, Any],
    expected_identity: dict[str, Any],
    remote: str,
    selected_paths: Sequence[str],
    manifest_path: str | None = None,
    expected_remote_head: str | None = None,
    base_sha: str | None = None,
    approved_outgoing_digest: str | None = None,
    authorized_commit: bool = False,
    authorized_push: bool = False,
    authorized_tracker: bool = False,
    authorized_branch_exception: bool = False,
    handoff_authorized: bool = False,
    authorized_owner_declaration: bool = False,
    allow_empty_selected: bool = False,
    actor: str | None = None,
    agent: str | None = None,
    session: str | None = None,
    allow_local_remote: bool = False,
) -> dict[str, Any]:
    root = Path(repo).resolve()
    worktree_root(root)
    branch = symbolic_branch(root)
    if not branch:
        raise DevflowError(
            CAPABILITY_MISSING,
            "checkpoint requires a named task branch; detached HEAD is not supported",
            {},
        )
    head = local_head(root)
    selected = validate_selected_files(root, selected_paths, allow_empty=allow_empty_selected)
    selected_set = set(selected)
    index = staged_path_conflicts(root, selected, allow_empty=allow_empty_selected)
    if not index["ok"]:
        raise DevflowError(
            INDEX_CONFLICT,
            "existing index has staged paths outside the selected set",
            index,
        )
    index["selected_staged"] = [
        entry for entry in index["staged_paths"] if entry["path"] in selected_set
    ]

    dirty = status_porcelain(root)
    dirty_selected = [entry for entry in dirty if entry["path"] in selected_set]
    dirty_unselected = [entry for entry in dirty if entry["path"] not in selected_set]
    sensitive = _scan_paths_for_sensitive_files(root, selected)
    if sensitive:
        raise DevflowError(
            PATH_INVALID,
            "selected paths include a sensitive file/content candidate",
            {"paths": sensitive},
        )

    repository = config.get("repository", {})
    expected_name = expected_identity.get("repository_full_name") or repository.get("full_name")
    if not isinstance(expected_name, str) or not expected_name:
        raise DevflowError(IDENTITY_MISMATCH, "expected repository full name is unavailable", {})
    fetch_identity = verify_remote_identity(
        root, remote, expected_name, push=False, allow_local_remote=allow_local_remote
    )
    push_identity = verify_remote_identity(
        root, remote, expected_name, push=True, allow_local_remote=allow_local_remote
    )
    urls = remote_urls(root, remote)
    same_target = _assert_same_read_write_target(
        fetch_identity,
        push_identity,
        urls["fetch_urls"],
        urls["push_urls"],
    )

    base_branch = repository.get("integration_branch")
    if not isinstance(base_branch, str) or not base_branch:
        raise DevflowError(CAPABILITY_MISSING, "configured integration branch is unavailable", {})
    task_branch_pattern = repository.get("task_branch_pattern", "devflow/<issue-number>-<slug>")
    assert_task_branch(
        branch,
        issue["number"],
        task_branch_pattern,
        base_branch,
        authorized_exception=authorized_branch_exception,
    )
    docs_root = (config.get("docs") or {}).get("root", "docs/devflow/tasks")
    try:
        validate_repo_relative_path(docs_root)
    except DevflowError as exc:
        raise DevflowError(PATH_INVALID, "docs root is invalid", {"docs_root": docs_root}) from exc

    discovery = _discover_or_propose(root, head, docs_root, issue["number"], manifest_path)
    resolved_manifest = validate_selected_files(root, [discovery["path"]])[0]
    if resolved_manifest in selected_set:
        raise DevflowError(
            PATH_INVALID,
            "manifest path must be committed separately from checkpoint code/document paths",
            {"manifest_path": resolved_manifest},
        )
    manifest_report = _read_manifest(root, resolved_manifest, expected_identity)
    manifest = manifest_report.pop("body", None)
    manifest_report["head_path_resolves"] = path_at_commit(root, head, resolved_manifest)[
        "path_resolves_at_sha"
    ]
    if manifest is not None:
        recorded_branch = manifest["checkpoint"]["branch"]
        recorded_base = manifest["checkpoint"]["base"]
        if recorded_branch != branch or recorded_base != base_branch:
            raise DevflowError(
                CONFLICT,
                "manifest checkpoint branch/base does not match the live task",
                {
                    "manifest_branch": recorded_branch,
                    "live_branch": branch,
                    "manifest_base": recorded_base,
                    "configured_base": base_branch,
                },
            )

    expected_head = expected_remote_head
    observed_head = remote_head(root, remote, branch)
    if expected_head is not None and not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", expected_head):
        raise DevflowError(PATH_INVALID, "expected remote head must be a full object ID", {})
    if expected_head is None:
        expected = {
            "expected_remote_head": observed_head,
            "pre_push_observed_head": observed_head,
            "matches": True,
            "basis": "observed_at_plan",
        }
    else:
        expected = expected_remote_head_matches(expected_head, observed_head)
        expected["basis"] = "caller_supplied"

    resolved_base_sha, base_source = _resolve_base_sha(root, remote, base_branch, base_sha)
    if observed_head is not None and not is_ancestor(root, observed_head, head):
        raise DevflowError(
            CAPABILITY_MISSING,
            "local task HEAD does not descend from the observed remote task HEAD",
            {"pre_push_observed_head": observed_head, "local_head": head},
        )
    if not is_ancestor(root, resolved_base_sha, head):
        raise DevflowError(
            CONFLICT,
            "configured base revision is not an ancestor of local HEAD",
            {"base_sha": resolved_base_sha, "local_head": head},
        )
    outgoing = _outgoing_evidence(root, resolved_base_sha, head, observed_head)
    push_paths = {entry["path"] for paths in outgoing["push"]["paths"].values() for entry in paths}
    history_paths = {
        entry["path"]
        for paths in outgoing["history"]["paths"].values()
        for entry in paths
    }
    unselected_push_paths = sorted(push_paths - selected_set)
    unselected_history_paths = sorted(history_paths - selected_set)
    outgoing_approved = bool(
        approved_outgoing_digest and approved_outgoing_digest == outgoing["push"]["digest"]
    )
    if approved_outgoing_digest and not outgoing_approved:
        raise DevflowError(
            OUTGOING_RANGE_UNAPPROVED,
            "approved outgoing digest does not match the inspected commit range",
            {
                "approved": approved_outgoing_digest,
                "observed": outgoing["push"]["digest"],
                "commits": outgoing["push"]["commits"],
            },
        )

    owner = owner_status(
        manifest,
        issue,
        actor,
        agent=agent,
        session=session,
        branch=branch,
        checkpoint_sha=(manifest or {}).get("checkpoint", {}).get("recorded_sha", head),
        handoff_authorized=handoff_authorized,
    )
    handoff = (manifest or {}).get("handoff") if isinstance((manifest or {}).get("handoff"), dict) else {}
    handoff_remote_state = None
    if handoff.get("state") == "persisted":
        if observed_head is None:
            handoff_remote_state = "unknown"
        else:
            handoff_remote_state = _remote_handoff_state(
                root,
                observed_head,
                resolved_manifest,
                expected_identity,
                handoff,
            )
        owner["handoff_remote_state"] = handoff_remote_state
        if handoff_remote_state != "confirmed":
            owner["can_continue_without_handoff"] = False
            owner["reasons"].append(
                "persisted handoff is not confirmed on the remote task ref"
            )
    if owner["state"] in OWNER_BLOCKING_STATES or (
        owner["state"] == "HANDOFF_PENDING_PERSISTENCE" and not owner["can_continue_without_handoff"]
    ):
        raise DevflowError(CONFLICT, "checkpoint owner/handoff preflight did not pass", owner)
    if owner["state"] == "OWNER_UNCLAIMED":
        assignees = owner.get("issue_assignees") or []
        if len(assignees) > 1 or (assignees and assignees != [actor]):
            raise DevflowError(
                CONFLICT,
                "unclaimed manifest conflicts with the existing Issue assignee",
                {"actor": actor, "assignees": assignees},
            )

    missing_authorizations: list[str] = []
    if owner["state"] == "OWNER_UNCLAIMED":
        missing_authorizations.append("manifest owner declaration")
        if not authorized_owner_declaration:
            missing_authorizations.append("explicit owner declaration authorization")
    if dirty_selected and not authorized_commit:
        missing_authorizations.append("commit selected paths")
    if outgoing["push"]["commits"] and not authorized_push:
        missing_authorizations.append("push outgoing commit range")
    if outgoing["push"]["commits"] and not outgoing_approved:
        missing_authorizations.append("approve outgoing commit range digest")
    if authorized_push and dirty_selected and not authorized_commit:
        missing_authorizations.append("commit selected paths before push")
    if owner.get("handoff_remote_state") in {"local_only", "unknown"}:
        missing_authorizations.append("push the persisted handoff commit and confirm the remote target")
    if not authorized_tracker:
        missing_authorizations.append("Issue snapshot update (optional separate step)")

    return {
        "ok": True,
        "mode": "checkpoint_plan",
        "repository": {
            "id": expected_identity.get("repository_id"),
            "full_name": expected_name,
        },
        "issue": {
            "number": issue["number"],
            "node_id": expected_identity.get("issue_node_id"),
            "status": (issue.get("lifecycle") or {}).get("state"),
        },
        "branch": branch,
        "base": {"branch": base_branch, "sha": resolved_base_sha, "source": base_source},
        "local_head": head,
        "remote": {
            "name": remote,
            "fetch_identity": fetch_identity,
            "push_identity": push_identity,
            "fetch_urls": urls["fetch_urls"],
            "push_urls": urls["push_urls"],
            "same_read_write_target": same_target,
            **expected,
            "actual_remote_head_at_plan": observed_head,
            "actual_post_push_head": None,
            "residual_race": "pre_push_read_to_push",
            "cas_claimed": False,
        },
        "selected_paths": selected,
        "dirty_selected": dirty_selected,
        "dirty_unselected": dirty_unselected,
        "index": index,
        "sensitive_paths": sensitive,
        "manifest": {
            "path": resolved_manifest,
            "discovery": discovery,
            "report": manifest_report,
            "present": bool(manifest_report.get("present")),
        },
        "outgoing": {
            **outgoing,
            "source_revision": head,
            "destination_ref": "refs/heads/%s" % branch,
            "remote": remote,
            "unselected_paths_in_history": unselected_history_paths,
            "unselected_paths_in_push": unselected_push_paths,
            "approved": outgoing_approved,
            "approval_digest": approved_outgoing_digest,
        },
        "owner": owner,
        "authorization": {
            "commit": authorized_commit,
            "push": authorized_push,
            "tracker": authorized_tracker,
            "handoff": handoff_authorized,
            "owner_declaration": authorized_owner_declaration,
            "approved_outgoing_digest": approved_outgoing_digest,
            "missing": missing_authorizations,
        },
        "durable_boundary": "none",
        "write_performed": False,
        "claims": {
            "remote_recovery": False,
            "engineering_acceptance": False,
            "done": False,
        },
    }
