"""Fixed Git write operations for authorized checkpoints.

This module is deliberately not a general Git wrapper. Every operation has a
single explicit shape, uses literal pathspecs, respects or refuses configured
hooks/signing rather than bypassing them, and returns structured state without
raw stderr/stdout.
"""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path
from typing import Any, Sequence

from .errors import (
    CAPABILITY_MISSING,
    CONFLICT,
    FETCH_FAILED,
    GIT_SIDE_EFFECT,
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
    hooks_state,
    index_paths,
    remote_urls,
    resolve_ref,
    validate_repo_relative_path,
    validate_selected_files,
)

TEMP_FETCH_PREFIX = "refs/devflow/fetch/"
SAFE_REMOTE_NAME = re.compile(r"^[A-Za-z0-9._-]+$")
URL_REWRITE_RE = re.compile(r"^url\..*\.(insteadof|pushinsteadof)$", re.IGNORECASE)


def _bool_config(repo: str | Path, key: str) -> bool:
    result = _run_git(repo, ["config", "--bool", "--get", key], check=False)
    return result.returncode == 0 and result.stdout.decode("utf-8", errors="replace").strip() == "true"


def commit_policy(repo: str | Path) -> dict[str, Any]:
    """Report whether local commit hooks or signing are configured.

    Checkpoint authorization is not a quality/signing bypass. If a project
    policy is configured, the caller must stop instead of silently disabling it.
    """
    hooks = hooks_state(repo)
    signing = _bool_config(repo, "commit.gpgSign")
    hooks_path = hooks.get("core_hooks_path")
    hooks_path_disabled = bool(hooks_path) and Path(hooks_path).resolve() == Path(os.devnull).resolve()
    hooks_present = bool(hooks_path and not hooks_path_disabled) or bool(hooks.get("executable_hooks"))
    return {
        "hooks_path": hooks.get("core_hooks_path"),
        "executable_hooks": hooks.get("executable_hooks") or [],
        "hooks_present": hooks_present,
        "commit_signing": signing,
        "respected": not hooks_present and not signing,
    }


def assert_commit_policy(repo: str | Path) -> dict[str, Any]:
    policy = commit_policy(repo)
    if not policy["respected"]:
        raise DevflowError(
            GIT_SIDE_EFFECT,
            "repository hooks or commit signing are configured; checkpoint authorization does not bypass them",
            policy,
        )
    return policy


def push_policy(repo: str | Path, remote: str) -> dict[str, Any]:
    """Verify that one explicit refspec will be the only remote write.

    Tags, submodule pushes, mirror remotes, configured refspecs, multiple
    pushurls, and URL rewrites are rejected or explicitly overridden.
    """
    if not isinstance(remote, str) or not SAFE_REMOTE_NAME.fullmatch(remote):
        raise DevflowError(PATH_INVALID, "invalid push remote name", {"remote": remote})
    urls = remote_urls(repo, remote)
    if len(urls["push_urls"]) != 1:
        raise DevflowError(
            GIT_SIDE_EFFECT,
            "remote must have exactly one push URL",
            {"remote": remote, "push_urls": urls["push_urls"]},
        )
    rewrite = _run_git(
        repo,
        ["config", "--get-regexp", r"^url\..*\.(insteadof|pushinsteadof)$"],
        check=False,
    )
    if rewrite.returncode == 0 and rewrite.stdout.strip():
        raise DevflowError(
            GIT_SIDE_EFFECT,
            "Git URL rewrite configuration could redirect the checkpoint push",
            {"remote": remote},
        )
    remote_push = _run_git(repo, ["config", "--get-all", "remote.%s.push" % remote], check=False)
    if remote_push.returncode == 0 and remote_push.stdout.strip():
        raise DevflowError(
            GIT_SIDE_EFFECT,
            "remote has configured push refspecs; refusing an implicit multi-ref push",
            {"remote": remote},
        )
    mirror = _bool_config(repo, "remote.%s.mirror" % remote)
    if mirror:
        raise DevflowError(
            GIT_SIDE_EFFECT,
            "remote is configured as a mirror; refusing mirror push",
            {"remote": remote},
        )
    for key in ("push.gpgSign",):
        if _bool_config(repo, key):
            raise DevflowError(
                GIT_SIDE_EFFECT,
                "push signing is configured; checkpoint push cannot bypass it",
                {"config": key},
            )
    hooks = hooks_state(repo)
    if "pre-push" in (hooks.get("executable_hooks") or []):
        raise DevflowError(
            GIT_SIDE_EFFECT,
            "a pre-push hook is configured; checkpoint authorization does not bypass project policy",
            {"hooks_path": hooks.get("core_hooks_path"), "executable_hooks": hooks.get("executable_hooks")},
        )
    return {
        "remote": remote,
        "push_url": urls["push_urls"][0],
        "push_url_count": 1,
        "follow_tags_overridden": _bool_config(repo, "push.followTags"),
        "recurse_submodules_overridden": _run_git(
            repo, ["config", "--get", "push.recurseSubmodules"], check=False
        ).stdout.decode("utf-8", errors="replace").strip() or None,
        "mirror": mirror,
        "url_rewrite": False,
        "configured_push_refspecs": False,
    }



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
    policy = assert_commit_policy(repo)
    result = _run_git(
        repo,
        ["commit", "-m", message],
        check=False,
    )
    if result.returncode:
        raise DevflowError(
            CAPABILITY_MISSING,
            "checkpoint commit failed",
            {"error_class": _git_error_class(result.stderr), "policy": policy},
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
    policy = push_policy(repo, remote)
    result = _run_git(
        repo,
        [
            "push",
            "--porcelain",
            "--no-follow-tags",
            "--recurse-submodules=no",
            remote,
            "%s:refs/heads/%s" % (source_sha, branch),
        ],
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
        "push_url": policy["push_url"],
        "config": {
            "follow_tags_overridden": policy["follow_tags_overridden"],
            "recurse_submodules_overridden": bool(policy["recurse_submodules_overridden"]),
            "mirror": policy["mirror"],
            "url_rewrite": policy["url_rewrite"],
            "configured_push_refspecs": policy["configured_push_refspecs"],
        },
        "status": status,
        "returncode": result.returncode,
        "error_class": None if result.returncode == 0 else _git_error_class(result.stderr),
        "raw_output_exposed": False,
    }


def raise_for_push_status(result: dict[str, Any]) -> None:
    if result.get("status") == "push_rejected":
        raise DevflowError(PUSH_REJECTED, "push was rejected", result)
    if result.get("status") == "push_unknown":
        raise DevflowError(PUSH_UNKNOWN, "push result is unknown", result)
