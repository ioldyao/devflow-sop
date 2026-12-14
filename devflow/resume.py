"""Read-only checkpoint resume discovery (Slice A)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .errors import (
    BRANCH_AMBIGUOUS,
    BRANCH_MISSING,
    BRANCH_NOT_TASK,
    EVIDENCE_MISSING,
    EVIDENCE_STALE,
    EVIDENCE_UNRECOVERABLE,
    FETCH_REQUIRED,
    HANDOFF_REQUIRED,
    HEAD_DIVERGED,
    HEAD_MATCH,
    HEAD_MOVED,
    HEAD_UNKNOWN,
    IDENTITY_MISMATCH,
    MANIFEST_HISTORICAL,
    MANIFEST_MISSING,
    MANIFEST_PATH_UNKNOWN,
    OWNER_CONFLICT,
    PATH_INVALID,
    RECOVERY_BLOCKED,
    REMOTE_OBJECTS_UNREADABLE,
    DevflowError,
)
from .gitfacts import (
    _run_git,
    assert_task_branch,
    discover_manifest_path,
    discover_task_branches,
    is_ancestor,
    last_commit_touching,
    local_head,
    object_type,
    outgoing_commits,
    path_at_commit,
    ref_contains_commit,
    remote_head,
    resolve_ref,
    status_porcelain,
    symbolic_branch,
    validate_repo_relative_path,
    verify_remote_identity,
    worktree_root,
)
from .gitwrite import TEMP_FETCH_PREFIX, controlled_fetch
from .manifest import validate_manifest_text
from .ownership import owner_status


OWNER_CONFLICT_STATES = {"OWNER_CONFLICT", "HANDOFF_CONFLICT", "SESSION_CHANGED"}
HANDOFF_BLOCKING_STATES = {"HANDOFF_REQUIRED"}


def _identity_from_issue(repository: dict[str, Any], issue: dict[str, Any]) -> dict[str, Any]:
    repo_id = repository.get("node_id") or repository.get("id")
    number = issue.get("number")
    issue_node_id = issue.get("node_id")
    if not isinstance(repo_id, str) or not isinstance(number, int) or isinstance(number, bool) or not isinstance(issue_node_id, str):
        raise DevflowError(
            IDENTITY_MISMATCH,
            "live repository/issue node identity is incomplete; numeric IDs cannot substitute for node IDs",
            {},
        )
    full_name = repository.get("full_name")
    if not isinstance(full_name, str) or not full_name:
        raise DevflowError(IDENTITY_MISMATCH, "live repository full name is unavailable", {})
    return {
        "repository_id": repo_id,
        "repository_full_name": full_name,
        "issue_number": number,
        "issue_node_id": issue_node_id,
    }


def _manifest_at_path(
    repo: str | Path,
    sha: str,
    path: str,
    expected_identity: dict[str, Any],
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    resolved = path_at_commit(repo, sha, path)
    if not resolved["path_resolves_at_sha"]:
        return None, {"state": MANIFEST_MISSING, "error": MANIFEST_MISSING, "path": path, "sha": sha}
    if not resolved.get("is_file"):
        return None, {
            "state": MANIFEST_MISSING,
            "error": MANIFEST_MISSING,
            "path": path,
            "sha": sha,
            "reason": "not_a_regular_file",
        }
    result = _run_git(repo, ["show", "%s:%s" % (sha, path)])
    manifest, report = validate_manifest_text(result.stdout, expected_identity=expected_identity)
    report["state"] = "valid"
    report["source_commit"] = sha
    return manifest, report


def _document_evidence(
    repo: str | Path,
    entry: dict[str, Any],
    observed_refs: list[dict[str, str]],
    confirmation_refs: list[dict[str, str]],
) -> dict[str, Any]:
    path = validate_repo_relative_path(entry["path"])
    sha = entry["sha"]
    object_local = object_type(repo, sha) == "commit"
    resolved = path_at_commit(repo, sha, path) if object_local else {
        "object_local": False,
        "path_resolves_at_sha": False,
        "type": None,
        "is_file": False,
    }
    document_file = bool(resolved["path_resolves_at_sha"] and resolved.get("is_file"))
    observed_containing: list[str] = []
    confirmed_containing: list[str] = []
    if object_local:
        for ref in observed_refs:
            try:
                if ref_contains_commit(repo, ref["sha"], sha):
                    observed_containing.append(ref["ref"])
            except DevflowError:
                continue
        for ref in confirmation_refs:
            try:
                if ref_contains_commit(repo, ref["sha"], sha):
                    confirmed_containing.append(ref["ref"])
            except DevflowError:
                continue
    remote_confirmed = bool(confirmed_containing)
    if not document_file:
        state = EVIDENCE_MISSING
    elif remote_confirmed:
        state = "remote_recoverable_confirmed"
    else:
        state = EVIDENCE_UNRECOVERABLE
    return {
        "path": path,
        "sha": sha,
        "object_local": object_local,
        "path_resolves_at_sha": document_file,
        "object_mode": resolved.get("mode"),
        "is_symlink": bool(resolved.get("is_symlink")),
        "is_gitlink": bool(resolved.get("is_gitlink")),
        "is_tree": bool(resolved.get("is_tree")),
        "remote_ref_contains": bool(observed_containing),
        "remote_recoverable_confirmed": remote_confirmed,
        "containing_refs": observed_containing,
        "confirmed_refs": confirmed_containing,
        "state": state,
    }


def _revision_evidence(
    repo: str | Path,
    entry: dict[str, Any] | None,
    observed_refs: list[dict[str, str]],
    confirmation_refs: list[dict[str, str]],
    live_remote_head: str,
) -> dict[str, Any] | None:
    if not isinstance(entry, dict):
        return None
    sha = entry.get("sha")
    if not isinstance(sha, str):
        return {"state": EVIDENCE_MISSING, "sha": None}
    object_local = object_type(repo, sha) == "commit"
    observed_containing: list[str] = []
    confirmed_containing: list[str] = []
    if object_local:
        for ref in observed_refs:
            try:
                if ref_contains_commit(repo, ref["sha"], sha):
                    observed_containing.append(ref["ref"])
            except DevflowError:
                continue
        for ref in confirmation_refs:
            try:
                if ref_contains_commit(repo, ref["sha"], sha):
                    confirmed_containing.append(ref["ref"])
            except DevflowError:
                continue
    if confirmed_containing:
        state = "remote_recoverable_confirmed"
    elif not object_local:
        state = EVIDENCE_MISSING
    else:
        state = EVIDENCE_UNRECOVERABLE
    return {
        **entry,
        "sha": sha,
        "object_local": object_local,
        "remote_ref_contains": bool(observed_containing),
        "remote_recoverable_confirmed": bool(confirmed_containing),
        "containing_refs": observed_containing,
        "confirmed_refs": confirmed_containing,
        "stale": sha != live_remote_head,
        "state": state,
    }


def _validate_supplied_refs(refs: list[dict[str, str]]) -> list[dict[str, str]]:
    normalized = []
    for ref in refs:
        if not isinstance(ref, dict) or not isinstance(ref.get("ref"), str) or not isinstance(ref.get("sha"), str):
            raise DevflowError(REMOTE_OBJECTS_UNREADABLE, "supplied fetched ref evidence is malformed", {})
        if not ref["ref"].startswith("refs/devflow/fetch/"):
            raise DevflowError(
                PATH_INVALID,
                "fetched ref evidence must use a dedicated refs/devflow/fetch/ temporary ref",
                {"ref": ref["ref"]},
            )
        if object_id_invalid(ref["sha"]):
            raise DevflowError(REMOTE_OBJECTS_UNREADABLE, "supplied fetched ref evidence is invalid", {})
        normalized.append(
            {
                "ref": ref["ref"],
                "sha": ref["sha"],
                "source": "caller_local_ref_claim",
                "remote_recoverability_proof": False,
            }
        )
    return normalized


def object_id_invalid(value: str) -> bool:
    return len(value) not in {40, 64} or any(char not in "0123456789abcdef" for char in value)


def _no_manifest_report(
    *,
    repo: str | Path,
    identity: dict[str, Any],
    issue: dict[str, Any],
    remote: str,
    remote_identity: dict[str, Any],
    branch: str,
    live_remote_head: str,
    candidates: list[dict[str, str]],
    blocker: str,
    current_actor: str | None,
    current_agent: str | None,
    current_session: str | None,
    fetch_required: bool = False,
) -> dict[str, Any]:
    current_head = local_head(repo)
    local = _local_task_state(repo, branch, live_remote_head, current_head)
    owner = owner_status(None, issue, current_actor, agent=current_agent, session=current_session)
    blockers = [blocker]
    if local["local_only"] and not fetch_required:
        blockers.append("LOCAL_ONLY")
    return {
        "ok": True,
        "mode": "resume_read_only",
        "identity": identity,
        "issue": {
            "number": issue["number"],
            "node_id": issue.get("node_id"),
            "status": (issue.get("lifecycle") or {}).get("state"),
            "updated_at": issue.get("updated_at"),
            "snapshot_drift": None,
        },
        "branch": {"name": branch, "candidates": candidates},
        "remote": {
            "name": remote,
            "identity": remote_identity,
            "head": live_remote_head,
            "refs": [],
            "remote_tip_recoverability_confirmed": False,
            "fetch": None,
        },
        "local": {"head": current_head, **{key: value for key, value in local.items() if key != "dirty"}},
        "manifest": {
            "path": None,
            "source": None,
            "manifest_commit": None,
            "historical": False,
            "report": {"state": blocker},
            "recorded_checkpoint_sha": None,
            "checkpoint_object_local": False,
            "checkpoint_remote_recoverable_confirmed": False,
            "checkpoint_containing_refs": [],
            "checkpoint_confirmed_refs": [],
            "head_state": HEAD_UNKNOWN,
            "recovery": None,
        },
        "documents": {},
        "evidence": {"validation": None, "review": None, "stale": {"validation": False, "review": False}},
        "owner": owner,
        "local_ref_claims": [],
        "fetched_refs": [],
        "live_facts": {
            "issue_status": (issue.get("lifecycle") or {}).get("state"),
            "pull_requests": "not_collected",
            "checks": "not_collected",
            "dependencies": "not_collected",
            "collection": "issue_facts_only",
        },
        "blockers": sorted(set(blockers)),
        "eligible_for_implementation": False,
        "recommended_stage": "devflow-task",
        "recommended_next": "devflow-task",
        "writes": {"checkout": False, "commit": False, "push": False, "tracker": False, "claim": False},
        "claims": {
            "remote_checkpoint_recoverable": False,
            "recovery_artifacts_reachable": False,
            "recovery_context_complete": False,
            "remote_recovery": False,
            "engineering_acceptance": False,
            "done": False,
        },
    }


def _local_task_state(
    repo: str | Path,
    branch: str,
    live_remote_head: str,
    current_head: str,
) -> dict[str, Any]:
    current_branch = symbolic_branch(repo)
    local_task_ref = resolve_ref(repo, "refs/heads/%s" % branch)
    try:
        dirty = status_porcelain(repo)
    except DevflowError:
        dirty = [{"status": "??", "path": "<unreadable>", "original_path": None}]

    def relationship(local_sha: str | None) -> str:
        if local_sha is None:
            return "absent"
        if local_sha == live_remote_head:
            return "equal"
        if is_ancestor(repo, live_remote_head, local_sha):
            return "ahead"
        if is_ancestor(repo, local_sha, live_remote_head):
            return "behind"
        return "diverged"

    if current_branch == branch:
        relation = relationship(current_head)
        worktree_state = "dirty" if dirty else "clean"
        if relation == "equal":
            state = worktree_state
        else:
            state = relation
        task_ref_state = relation
    else:
        task_ref_state = relationship(local_task_ref)
        state = "different_branch"
        worktree_state = "dirty_on_other_branch" if dirty else "clean_other_branch"
    local_only = state in {"dirty", "ahead", "diverged"} or task_ref_state in {"ahead", "diverged"}
    return {
        "current_branch": current_branch,
        "task_branch_checked_out": current_branch == branch,
        "task_ref": local_task_ref,
        "task_ref_state": task_ref_state,
        "worktree_state": worktree_state,
        "state": state,
        "dirty": dirty,
        "local_only": local_only,
    }


def build_resume_report(
    *,
    repo: str | Path,
    repository: dict[str, Any],
    issue: dict[str, Any],
    remote: str,
    branch_pattern: str,
    docs_root: str,
    current_actor: str | None,
    current_agent: str | None = None,
    current_session: str | None = None,
    integration_branch: str | None = None,
    explicit_branch: str | None = None,
    explicit_manifest_path: str | None = None,
    fetched_refs: list[dict[str, str]] | None = None,
    fetch_authorized: bool = False,
    fetch_ref: str | None = None,
    live_facts: dict[str, Any] | None = None,
    allow_local_remote: bool = False,
    authorized_branch_exception: bool = False,
    handoff_authorized: bool = False,
) -> dict[str, Any]:
    """Build a resume report without checkout, commit, push, or tracker write.

    Caller-supplied `fetched_refs` are local claims only and never prove remote
    recoverability. Only an internally performed controlled fetch, explicitly
    authorized for this call, can do that. This function never fetches unless
    `fetch_authorized` is true.
    """
    identity = _identity_from_issue(repository, issue)
    root = Path(repo).resolve()
    worktree_root(root)
    remote_identity = verify_remote_identity(
        root,
        remote,
        identity["repository_full_name"],
        push=False,
        allow_local_remote=allow_local_remote,
    )
    candidates = discover_task_branches(
        root,
        remote,
        issue["number"],
        branch_pattern or "devflow/<issue-number>-<slug>",
        explicit_branches=[explicit_branch] if explicit_branch else [],
    )
    if not candidates:
        raise DevflowError(BRANCH_MISSING, "no remote task branch candidate was found", {"issue": issue["number"], "pattern": branch_pattern})
    if explicit_branch:
        candidates = [candidate for candidate in candidates if candidate["branch"] == explicit_branch]
        if not candidates:
            raise DevflowError(BRANCH_MISSING, "explicit task branch is not present on the remote", {"branch": explicit_branch})
    if len(candidates) > 1:
        raise DevflowError(BRANCH_AMBIGUOUS, "multiple task branch candidates require human selection", {"candidates": candidates})

    branch = candidates[0]["branch"]
    if integration_branch:
        assert_task_branch(
            branch,
            issue["number"],
            branch_pattern,
            integration_branch,
            authorized_exception=authorized_branch_exception,
        )
    live_remote_head = remote_head(repo, remote, branch)
    if live_remote_head is None:
        raise DevflowError(BRANCH_MISSING, "selected branch disappeared from the remote", {"branch": branch})
    local_ref_claims = _validate_supplied_refs(list(fetched_refs or []))
    for ref in local_ref_claims:
        resolved_ref = resolve_ref(repo, ref["ref"])
        if resolved_ref != ref["sha"]:
            raise DevflowError(
                REMOTE_OBJECTS_UNREADABLE,
                "caller-supplied fetched-ref evidence does not match the local temporary ref",
                {"ref": ref["ref"], "expected_sha": ref["sha"], "observed_sha": resolved_ref},
            )
    controlled = None
    if fetch_authorized:
        if not fetch_ref or not fetch_ref.startswith(TEMP_FETCH_PREFIX):
            raise DevflowError(
                PATH_INVALID,
                "authorized fetch requires a dedicated refs/devflow/fetch/ destination",
                {"ref": fetch_ref},
            )
        controlled = controlled_fetch(repo, remote, branch, fetch_ref)
        if controlled["sha"] != live_remote_head:
            raise DevflowError(
                REMOTE_OBJECTS_UNREADABLE,
                "controlled fetch did not resolve to the live remote head; remote may have changed",
                {
                    "live_remote_head": live_remote_head,
                    "fetched_head": controlled["sha"],
                    "ref": fetch_ref,
                },
            )
    remote_ref = {"ref": "refs/heads/%s" % branch, "sha": live_remote_head, "source": "live_remote_ref"}
    observed_refs = [remote_ref]
    confirmation_refs: list[dict[str, str]] = []
    if controlled is not None:
        observed_refs.append(controlled)
        confirmation_refs.append(controlled)
        tip_remote_confirmed = True
    else:
        tip_remote_confirmed = False
    tip_type = object_type(repo, live_remote_head)
    if tip_type == "missing":
        return _no_manifest_report(
            repo=repo,
            identity=identity,
            issue=issue,
            remote=remote,
            remote_identity=remote_identity,
            branch=branch,
            live_remote_head=live_remote_head,
            candidates=candidates,
            blocker=FETCH_REQUIRED,
            current_actor=current_actor,
            current_agent=current_agent,
            current_session=current_session,
            fetch_required=True,
        )
    if tip_type != "commit":
        return _no_manifest_report(
            repo=repo,
            identity=identity,
            issue=issue,
            remote=remote,
            remote_identity=remote_identity,
            branch=branch,
            live_remote_head=live_remote_head,
            candidates=candidates,
            blocker=REMOTE_OBJECTS_UNREADABLE,
            current_actor=current_actor,
            current_agent=current_agent,
            current_session=current_session,
        )

    try:
        discovery = discover_manifest_path(
            repo,
            live_remote_head,
            docs_root,
            issue["number"],
            explicit_manifest=explicit_manifest_path,
        )
    except DevflowError as exc:
        if exc.code != MANIFEST_PATH_UNKNOWN:
            raise
        locator_path = "%s/%d/manifest.path" % (docs_root.rstrip("/"), issue["number"])
        if path_at_commit(repo, live_remote_head, locator_path)["path_resolves_at_sha"]:
            raise
        return _no_manifest_report(
            repo=repo,
            identity=identity,
            issue=issue,
            remote=remote,
            remote_identity=remote_identity,
            branch=branch,
            live_remote_head=live_remote_head,
            candidates=candidates,
            blocker=MANIFEST_PATH_UNKNOWN,
            current_actor=current_actor,
            current_agent=current_agent,
            current_session=current_session,
        )
    manifest_path = discovery.get("path")
    if manifest_path is None:
        return _no_manifest_report(
            repo=repo,
            identity=identity,
            issue=issue,
            remote=remote,
            remote_identity=remote_identity,
            branch=branch,
            live_remote_head=live_remote_head,
            candidates=candidates,
            blocker=MANIFEST_PATH_UNKNOWN,
            current_actor=current_actor,
            current_agent=current_agent,
            current_session=current_session,
        )
    manifest_commit = discovery.get("commit") or live_remote_head
    if not discovery.get("historical"):
        manifest_commit = last_commit_touching(repo, live_remote_head, manifest_path) or manifest_commit
    if manifest_commit != live_remote_head and not is_ancestor(repo, manifest_commit, live_remote_head):
        raise DevflowError(
            MANIFEST_PATH_UNKNOWN,
            "selected manifest commit is not on the selected remote branch history",
            {"manifest_commit": manifest_commit, "remote_head": live_remote_head},
        )
    manifest, manifest_report = _manifest_at_path(repo, manifest_commit, manifest_path, identity)
    if manifest is None:
        return _no_manifest_report(
            repo=repo,
            identity=identity,
            issue=issue,
            remote=remote,
            remote_identity=remote_identity,
            branch=branch,
            live_remote_head=live_remote_head,
            candidates=candidates,
            blocker=MANIFEST_MISSING,
            current_actor=current_actor,
            current_agent=current_agent,
            current_session=current_session,
        )
    manifest_report["historical_manifest"] = manifest_commit != live_remote_head
    manifest_report["manifest_path"] = manifest_path
    manifest_to_remote_commits: int | None = 0
    if manifest_commit != live_remote_head:
        try:
            manifest_to_remote_commits = len(outgoing_commits(repo, manifest_commit, live_remote_head))
        except DevflowError:
            manifest_to_remote_commits = None

    recorded_sha = manifest["checkpoint"]["recorded_sha"]
    checkpoint_object = object_type(repo, recorded_sha) == "commit"
    checkpoint_observed_refs = []
    checkpoint_confirmed_refs = []
    if checkpoint_object:
        for ref in observed_refs:
            try:
                if ref_contains_commit(repo, ref["sha"], recorded_sha):
                    checkpoint_observed_refs.append(ref["ref"])
            except DevflowError:
                continue
        for ref in confirmation_refs:
            try:
                if ref_contains_commit(repo, ref["sha"], recorded_sha):
                    checkpoint_confirmed_refs.append(ref["ref"])
            except DevflowError:
                continue
    checkpoint_remote_confirmed = bool(checkpoint_confirmed_refs)

    if live_remote_head == manifest_commit:
        head_state = HEAD_MATCH
    elif not checkpoint_object:
        head_state = HEAD_UNKNOWN
    elif checkpoint_observed_refs:
        head_state = HEAD_MOVED
    else:
        head_state = HEAD_DIVERGED

    documents = {
        name: _document_evidence(repo, entry, observed_refs, confirmation_refs)
        for name, entry in manifest.get("documents", {}).items()
    }
    verification = manifest.get("verification")
    review = manifest.get("review")
    validation_evidence = _revision_evidence(
        repo, verification, observed_refs, confirmation_refs, live_remote_head
    )
    review_evidence = _revision_evidence(
        repo, review, observed_refs, confirmation_refs, live_remote_head
    )
    stale_evidence = {
        "validation": bool(validation_evidence and validation_evidence.get("stale")),
        "review": bool(review_evidence and review_evidence.get("stale")),
    }
    evidence_blocking = any(
        item is not None and item.get("state") in {EVIDENCE_MISSING, EVIDENCE_UNRECOVERABLE}
        for item in (validation_evidence, review_evidence)
    )
    owner = owner_status(
        manifest,
        issue,
        current_actor,
        agent=current_agent,
        session=current_session,
        branch=branch,
        checkpoint_sha=recorded_sha,
        handoff_authorized=handoff_authorized,
        manifest_historical=manifest_report.get("historical_manifest", False),
    )
    if owner["state"] in OWNER_CONFLICT_STATES:
        owner_code = OWNER_CONFLICT
    elif owner["state"] in HANDOFF_BLOCKING_STATES:
        owner_code = HANDOFF_REQUIRED
    else:
        owner_code = None

    live_lifecycle = issue.get("lifecycle") if isinstance(issue.get("lifecycle"), dict) else {}
    live_status = live_lifecycle.get("state")
    issue_snapshot = issue.get("snapshot")
    recovery = manifest.get("recovery")
    snapshot_drift = None
    if isinstance(issue_snapshot, dict) and isinstance(recovery, dict):
        shared = [key for key in ("completed", "remaining", "blockers", "next") if key in issue_snapshot and key in recovery]
        snapshot_drift = {
            "%s_differs" % key: issue_snapshot.get(key) != recovery.get(key)
            for key in shared
        }

    current_head = local_head(repo)
    local = _local_task_state(repo, branch, live_remote_head, current_head)
    dirty = local["dirty"]
    local_only = local["local_only"]
    blockers = []
    if manifest_report.get("recovery_state") != "complete":
        blockers.append("RECOVERY_CONTEXT_INSUFFICIENT")
    if owner_code:
        blockers.append(owner_code)
    if head_state in {HEAD_DIVERGED, HEAD_UNKNOWN}:
        blockers.append(head_state)
    if manifest_report.get("historical_manifest"):
        blockers.append(MANIFEST_HISTORICAL)
    if any(item["state"] == EVIDENCE_UNRECOVERABLE for item in documents.values()):
        blockers.append(EVIDENCE_UNRECOVERABLE)
    if any(item["state"] == EVIDENCE_MISSING for item in documents.values()):
        blockers.append(EVIDENCE_MISSING)
    if any(stale_evidence.values()):
        blockers.append(EVIDENCE_STALE)
    if evidence_blocking:
        blockers.append(EVIDENCE_UNRECOVERABLE)
    if snapshot_drift and any(snapshot_drift.values()):
        blockers.append("ISSUE_DRIFT")
    if local_only:
        blockers.append("LOCAL_ONLY")
    recovery_blockers = recovery.get("blockers") if isinstance(recovery, dict) else None
    if isinstance(recovery_blockers, list) and recovery_blockers:
        blockers.append(RECOVERY_BLOCKED)

    documents_confirmed = all(
        item["remote_recoverable_confirmed"] for item in documents.values()
    ) if documents else True
    evidence_confirmed = all(
        item is None or item.get("remote_recoverable_confirmed")
        for item in (validation_evidence, review_evidence)
    )
    checkpoint_recoverable = bool(checkpoint_remote_confirmed and documents_confirmed and evidence_confirmed)
    artifacts_reachable = checkpoint_recoverable
    blocker_set = set(blockers)
    issue_closed = bool(
        issue.get("issue_state") == "closed"
        or live_status in {"Done", "Not planned", "Duplicate"}
    )
    if issue_closed:
        recommended_stage = "done"
        eligible_for_implementation = False
    elif owner_code:
        recommended_stage = "devflow-task"
        eligible_for_implementation = False
    elif blocker_set & {"RECOVERY_CONTEXT_INSUFFICIENT", MANIFEST_MISSING, MANIFEST_PATH_UNKNOWN, MANIFEST_HISTORICAL}:
        recommended_stage = "devflow-task"
        eligible_for_implementation = False
    elif blocker_set & {EVIDENCE_MISSING, EVIDENCE_UNRECOVERABLE}:
        recommended_stage = "devflow-checkpoint"
        eligible_for_implementation = False
    elif EVIDENCE_STALE in blocker_set:
        recommended_stage = "devflow-review"
        eligible_for_implementation = False
    elif blocker_set:
        recommended_stage = "devflow-task"
        eligible_for_implementation = False
    else:
        recommended_stage = "devflow-implement"
        eligible_for_implementation = True
    live_facts = live_facts or {
        "issue_status": live_status,
        "pull_requests": "not_collected",
        "checks": "not_collected",
        "dependencies": "not_collected",
        "collection": "issue_facts_only",
    }
    return {
        "ok": True,
        "mode": "resume_read_only",
        "identity": identity,
        "issue": {
            "number": issue["number"],
            "node_id": issue.get("node_id"),
            "status": live_status,
            "updated_at": issue.get("updated_at"),
            "snapshot_drift": snapshot_drift,
        },
        "branch": {"name": branch, "candidates": candidates},
        "remote": {
            "name": remote,
            "identity": remote_identity,
            "head": live_remote_head,
            "refs": observed_refs,
            "remote_tip_recoverability_confirmed": tip_remote_confirmed,
            "fetch": controlled,
        },
        "local": {
            "head": current_head,
            "dirty": dirty,
            **{key: value for key, value in local.items() if key != "dirty"},
        },
        "manifest": {
            "path": manifest_path,
            "source": discovery.get("source"),
            "manifest_commit": manifest_commit,
            "historical": manifest_report["historical_manifest"],
            "manifest_to_remote_commits": manifest_to_remote_commits,
            "report": {key: value for key, value in manifest_report.items() if key != "recovery_missing"} | {
                "recovery_missing": manifest_report.get("recovery_missing", [])
            },
            "recorded_checkpoint_sha": recorded_sha,
            "checkpoint_object_local": checkpoint_object,
            "checkpoint_remote_recoverable_confirmed": checkpoint_remote_confirmed,
            "checkpoint_containing_refs": checkpoint_observed_refs,
            "checkpoint_confirmed_refs": checkpoint_confirmed_refs,
            "head_state": head_state,
            "recovery": recovery,
        },
        "documents": documents,
        "evidence": {
            "validation": validation_evidence,
            "review": review_evidence,
            "stale": stale_evidence,
            "revision_reachable": not evidence_blocking,
        },
        "owner": owner,
        "local_ref_claims": local_ref_claims,
        "fetched_refs": local_ref_claims,
        "live_facts": live_facts,
        "blockers": sorted(blocker_set),
        "eligible_for_implementation": eligible_for_implementation,
        "recommended_stage": recommended_stage,
        "recommended_next": recommended_stage,
        "writes": {"checkout": False, "commit": False, "push": False, "tracker": False, "claim": False},
        "claims": {
            "remote_checkpoint_recoverable": checkpoint_recoverable,
            "recovery_artifacts_reachable": artifacts_reachable,
            "recovery_context_complete": manifest_report.get("recovery_state") == "complete",
            "remote_recovery": bool(
                artifacts_reachable and manifest_report.get("recovery_state") == "complete"
            ),
            "engineering_acceptance": False,
            "done": False,
        },
    }
