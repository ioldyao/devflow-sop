"""Fixed Git write operations for authorized checkpoints.

This module is deliberately not a general Git wrapper. Every operation has a
single explicit shape, disables hooks and signing, uses literal pathspecs, and
returns structured state without raw stderr/stdout.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any, Sequence

from .errors import (
    CAPABILITY_MISSING,
    CONFLICT,
    FETCH_FAILED,
    INDEX_CONFLICT,
    PATH_INVALID,
    PUSH_REJECTED,
    PUSH_UNKNOWN,
    DevflowError,
)
from .gitfacts import (
    SHA_RE,
    _git_error_class,
    _run_git,
    commit_paths,
    index_paths,
    resolve_ref,
    validate_repo_relative_path,
    validate_selected_files,
)

TEMP_FETCH_PREFIX = "refs/devflow/fetch/"


def _safe_path(root: Path, value: str) -> Path:
    validate_repo_relative_path(value)
    candidate = root.joinpath(*value.split("/"))
    resolved_parent = candidate.parent.resolve(strict=False)
    if not resolved_parent.is_relative_to(root):
        raise DevflowError(PATH_INVALID, "path escapes repository", {"path": value})
    if candidate.is_symlink():
        raise DevflowError(PATH_INVALID, "symlink write target is forbidden", {"path": value})
    return candidate


def index_entries(repo: str | Path, paths: Sequence[str]) -> list[dict[str, str]]:
    selected = validate_selected_files(repo, paths, allow_empty=True)
    if not selected:
        return []
    result = _run_git(repo, ["ls-files", "-s", "-z", "--", *selected])
    entries: list[dict[str, str]] = []
    for record in result.stdout.split(b"\x00"):
        if not record:
            continue
        header, separator, path_bytes = record.partition(b"\t")
        fields = header.decode("ascii", errors="replace").split(" ")
        if not separator or len(fields) != 3:
            raise DevflowError(CAPABILITY_MISSING, "malformed index record", {})
        mode, object_id, stage = fields
        entries.append(
            {
                "mode": mode,
                "object": object_id,
                "stage": stage,
                "path": path_bytes.decode("utf-8", errors="replace"),
            }
        )
    return entries


def assert_index_ready(repo: str | Path, selected: Sequence[str], *, allow_empty: bool = False) -> dict[str, Any]:
    selected_set = set(validate_selected_files(repo, selected, allow_empty=allow_empty))
    staged = index_paths(repo)
    unexpected = [entry for entry in staged if entry["path"] not in selected_set]
    entries = index_entries(repo, selected)
    unmerged = [entry for entry in entries if entry["stage"] != "0"]
    if unexpected or unmerged:
        raise DevflowError(
            INDEX_CONFLICT,
            "index is not exactly the authorized selected set",
            {
                "unexpected_staged": unexpected,
                "unmerged": unmerged,
                "selected": sorted(selected_set),
            },
        )
    return {"selected": sorted(selected_set), "staged": staged, "entries": entries}


def stage_literals(repo: str | Path, selected: Sequence[str]) -> None:
    paths = validate_selected_files(repo, selected)
    result = _run_git(repo, ["add", "--", *paths], check=False)
    if result.returncode:
        raise DevflowError(
            CAPABILITY_MISSING,
            "staging selected paths failed",
            {"error_class": _git_error_class(result.stderr)},
        )


def commit_staged(repo: str | Path, message: str) -> str:
    if not isinstance(message, str) or not message.strip():
        raise DevflowError(PATH_INVALID, "commit message is required", {})
    result = _run_git(
        repo,
        ["-c", "core.hooksPath=" + os.devnull, "commit", "--no-verify", "--no-gpg-sign", "-m", message],
        check=False,
    )
    if result.returncode:
        raise DevflowError(
            CAPABILITY_MISSING,
            "checkpoint commit failed",
            {"error_class": _git_error_class(result.stderr)},
        )
    head = _run_git(repo, ["rev-parse", "--verify", "HEAD"])
    value = head.stdout.decode("utf-8", errors="replace").strip()
    if not SHA_RE.fullmatch(value):
        raise DevflowError(CAPABILITY_MISSING, "git returned an invalid commit ID", {})
    return value


def verify_commit_scope(repo: str | Path, commit_sha: str, expected_paths: Sequence[str]) -> dict[str, Any]:
    if not SHA_RE.fullmatch(commit_sha):
        raise DevflowError(PATH_INVALID, "commit ID must be full", {})
    expected = set(expected_paths)
    actual = {entry["path"] for entry in commit_paths(repo, commit_sha)}
    if expected != actual:
        raise DevflowError(
            CONFLICT,
            "actual commit path set does not match the authorized set",
            {"expected": sorted(expected), "actual": sorted(actual), "commit": commit_sha},
        )
    return {"commit": commit_sha, "paths": sorted(actual)}


def write_text_file(repo: str | Path, repo_path: str, text: str) -> None:
    root = Path(repo).resolve()
    candidate = _safe_path(root, repo_path)
    candidate.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".devflow-write-", dir=str(candidate.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(temporary, candidate)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def controlled_fetch(
    repo: str | Path,
    remote: str,
    branch: str,
    temp_ref: str,
    *,
    timeout: int = 120,
) -> dict[str, Any]:
    if not isinstance(remote, str) or not remote or remote.startswith("-"):
        raise DevflowError(PATH_INVALID, "invalid fetch remote", {})
    if not isinstance(branch, str) or not branch or branch.startswith("-") or ".." in branch:
        raise DevflowError(PATH_INVALID, "invalid fetch branch", {"branch": branch})
    if not isinstance(temp_ref, str) or not temp_ref.startswith(TEMP_FETCH_PREFIX):
        raise DevflowError(PATH_INVALID, "fetch destination must use the dedicated temporary namespace", {"ref": temp_ref})
    result = _run_git(
        repo,
        [
            "fetch",
            "--no-tags",
            "--no-recurse-submodules",
            "--no-write-fetch-head",
            "--no-auto-maintenance",
            "--no-auto-gc",
            "--no-write-commit-graph",
            "--atomic",
            remote,
            "+refs/heads/%s:%s" % (branch, temp_ref),
        ],
        timeout=timeout,
        check=False,
    )
    if result.returncode:
        raise DevflowError(
            FETCH_FAILED,
            "controlled fetch failed",
            {"remote": remote, "branch": branch, "error_class": _git_error_class(result.stderr)},
        )
    sha = resolve_ref(repo, temp_ref)
    if sha is None:
        raise DevflowError(FETCH_FAILED, "controlled fetch did not create the temporary ref", {"ref": temp_ref})
    return {
        "ref": temp_ref,
        "sha": sha,
        "remote": remote,
        "branch": branch,
        "method": "controlled_fetch",
        "target_verified": True,
    }


def push_explicit(
    repo: str | Path,
    remote: str,
    source_sha: str,
    branch: str,
    *,
    timeout: int = 120,
) -> dict[str, Any]:
    if not isinstance(remote, str) or not remote or remote.startswith("-"):
        raise DevflowError(PATH_INVALID, "invalid push remote", {})
    if not SHA_RE.fullmatch(source_sha):
        raise DevflowError(PATH_INVALID, "push source must be a full object ID", {"source": source_sha})
    if not isinstance(branch, str) or not branch or branch.startswith("-") or ".." in branch:
        raise DevflowError(PATH_INVALID, "invalid push branch", {"branch": branch})
    result = _run_git(
        repo,
        ["push", "--porcelain", "--no-verify", remote, "%s:refs/heads/%s" % (source_sha, branch)],
        timeout=timeout,
        check=False,
    )
    if result.returncode == 0:
        status = "push_command_succeeded"
    elif _git_error_class(result.stderr) == "push_rejected":
        status = "push_rejected"
    else:
        status = "push_unknown"
    return {
        "remote": remote,
        "source": source_sha,
        "destination_ref": "refs/heads/%s" % branch,
        "status": status,
        "returncode": result.returncode,
        "error_class": _git_error_class(result.stderr),
        "raw_output_exposed": False,
    }


def raise_for_push_status(result: dict[str, Any]) -> None:
    if result.get("status") == "push_rejected":
        raise DevflowError(PUSH_REJECTED, "push was rejected", result)
    if result.get("status") == "push_unknown":
        raise DevflowError(PUSH_UNKNOWN, "push result is unknown", result)
