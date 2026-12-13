"""Focused Git fact operations used by the read-only checkpoint flow.

All Git invocations are explicit argv queries with bounded output/time. This
module deliberately contains no checkout, fetch, commit, push, or ref mutation.
"""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Sequence
from urllib.parse import urlparse

from .errors import (
    BRANCH_AMBIGUOUS,
    BRANCH_MISSING,
    CAPABILITY_MISSING,
    GIT_MISSING,
    IDENTITY_MISMATCH,
    INDEX_CONFLICT,
    MANIFEST_PATH_UNKNOWN,
    OFFLINE,
    PATH_INVALID,
    REMOTE_OBJECTS_UNREADABLE,
    REMOTE_HEAD_CHANGED,
    DevflowError,
)
from .identity import GitRemote, discover_remotes, parse_remote_url
from .redact import redact_text, sanitize_remote_url

TIMEOUT_SECONDS = 15
MAX_OUTPUT_BYTES = 2 * 1024 * 1024
MAX_MANIFEST_HISTORY_COMMITS = 50
SHA_RE = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")


@dataclass(frozen=True)
class GitResult:
    argv: tuple[str, ...]
    returncode: int
    stdout: bytes
    stderr: bytes


def _run_git(
    repo_root: str | Path,
    args: Sequence[str],
    *,
    timeout: int = TIMEOUT_SECONDS,
    env_overrides: dict[str, str] | None = None,
    check: bool = True,
) -> GitResult:
    root = Path(repo_root).resolve()
    argv = ("git", "-C", str(root), *args)
    env = os.environ.copy()
    env.update({
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_PAGER": "cat",
        "PAGER": "cat",
    })
    if env_overrides:
        env.update(env_overrides)
    try:
        proc = subprocess.run(
            list(argv), capture_output=True, text=False, check=False, shell=False,
            timeout=timeout, env=env,
        )
    except FileNotFoundError as exc:
        raise DevflowError(GIT_MISSING, "git CLI is not installed", {}) from exc
    except subprocess.TimeoutExpired as exc:
        raise DevflowError(OFFLINE, "git command timed out", {"command": args[0] if args else "git"}) from exc
    if len(proc.stdout) > MAX_OUTPUT_BYTES or len(proc.stderr) > MAX_OUTPUT_BYTES:
        raise DevflowError(CAPABILITY_MISSING, "git output exceeded safety limit", {"command": args[0] if args else "git"})
    result = GitResult(tuple(argv), proc.returncode, proc.stdout, proc.stderr)
    if check and proc.returncode != 0:
        raise DevflowError(
            CAPABILITY_MISSING,
            "git read command failed",
            {
                "command": args[0] if args else "git",
                "returncode": proc.returncode,
                "stderr": redact_text(proc.stderr.decode("utf-8", errors="replace")[:2000]),
            },
        )
    return result


def _decode(data: bytes, field: str) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise DevflowError(CAPABILITY_MISSING, "git output is not UTF-8", {"field": field}) from exc


def repo_root(path: str | Path = ".") -> str:
    result = _run_git(path, ["rev-parse", "--show-toplevel"])
    return str(Path(_decode(result.stdout, "repo_root").strip()).resolve())


def local_head(path: str | Path = ".") -> str:
    result = _run_git(path, ["rev-parse", "--verify", "HEAD"])
    value = _decode(result.stdout, "head").strip()
    if not SHA_RE.fullmatch(value):
        raise DevflowError(CAPABILITY_MISSING, "git returned an invalid HEAD object ID", {})
    return value


def symbolic_branch(path: str | Path = ".") -> str | None:
    result = _run_git(path, ["symbolic-ref", "--quiet", "--short", "HEAD"], check=False)
    return _decode(result.stdout, "branch").strip() or None if result.returncode == 0 else None


def status_porcelain(path: str | Path = ".") -> list[dict[str, Any]]:
    result = _run_git(path, ["status", "--porcelain=v1", "-z", "--untracked-files=all"])
    fields = result.stdout.split(b"\x00")
    entries: list[dict[str, Any]] = []
    index = 0
    while index < len(fields):
        entry = fields[index]
        index += 1
        if not entry:
            continue
        if len(entry) < 4:
            raise DevflowError(CAPABILITY_MISSING, "unexpected porcelain status record", {})
        status = entry[:2].decode("ascii", errors="replace")
        path_value = _decode(entry[3:], "status.path")
        original = None
        if status[0] in {"R", "C"} or status[1] in {"R", "C"}:
            if index >= len(fields):
                raise DevflowError(CAPABILITY_MISSING, "rename record missing original path", {})
            original = _decode(fields[index], "status.original_path")
            index += 1
        entries.append({"status": status, "path": path_value, "original_path": original})
    return entries


def index_paths(path: str | Path = ".") -> list[dict[str, Any]]:
    result = _run_git(path, ["diff", "--cached", "--name-status", "-z", "--no-renames"])
    fields = result.stdout.split(b"\x00")
    entries: list[dict[str, Any]] = []
    index = 0
    while index < len(fields):
        status = fields[index].decode("ascii", errors="replace")
        index += 1
        if not status:
            continue
        if index >= len(fields):
            raise DevflowError(CAPABILITY_MISSING, "index record missing path", {})
        entries.append({"status": status, "path": _decode(fields[index], "index.path")})
        index += 1
    return entries


def validate_repo_relative_path(value: str) -> str:
    if not isinstance(value, str) or not value or "\x00" in value or "\\" in value:
        raise DevflowError(PATH_INVALID, "repo-relative POSIX path required", {})
    if value.startswith(("/", "~")) or re.match(r"^[A-Za-z]:", value):
        raise DevflowError(PATH_INVALID, "absolute path is forbidden", {"path": value})
    if any(part in {"", ".", ".."} for part in value.split("/")):
        raise DevflowError(PATH_INVALID, "path traversal or empty segment is forbidden", {"path": value})
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise DevflowError(PATH_INVALID, "path contains a control character", {"path": value})
    return value


def validate_selected_files(repo: str | Path, selected: Sequence[str]) -> list[str]:
    if not selected:
        raise DevflowError(PATH_INVALID, "at least one explicit file path is required", {})
    normalized: list[str] = []
    seen: set[str] = set()
    root = Path(repo).resolve()
    for value in selected:
        validate_repo_relative_path(value)
        pure = PurePosixPath(value)
        candidate = root.joinpath(*pure.parts)
        try:
            resolved_parent = candidate.parent.resolve(strict=False)
            if not resolved_parent.is_relative_to(root):
                raise DevflowError(PATH_INVALID, "selected path escapes repository through parent", {"path": value})
            if candidate.exists() or candidate.is_symlink():
                resolved = candidate.resolve(strict=True)
                if not resolved.is_relative_to(root):
                    raise DevflowError(PATH_INVALID, "selected path escapes repository through symlink", {"path": value})
                if resolved.is_dir():
                    raise DevflowError(PATH_INVALID, "directories are not accepted in Slice A selected files", {"path": value})
        except OSError as exc:
            raise DevflowError(PATH_INVALID, "selected path cannot be resolved safely", {"path": value}) from exc
        lowered = value.casefold()
        if lowered == ".git" or lowered.startswith(".git/") or "/.git/" in lowered:
            raise DevflowError(PATH_INVALID, "Git internal paths are forbidden", {"path": value})
        if value not in seen:
            seen.add(value)
            normalized.append(value)
    return normalized


def staged_path_conflicts(repo: str | Path, selected: Sequence[str]) -> dict[str, Any]:
    selected_set = set(validate_selected_files(repo, selected))
    staged = index_paths(repo)
    unexpected = [entry for entry in staged if entry["path"] not in selected_set]
    return {
        "ok": not unexpected,
        "selected_paths": sorted(selected_set),
        "staged_paths": staged,
        "unexpected_staged": unexpected,
        "error": INDEX_CONFLICT if unexpected else None,
    }


def remotes(repo: str | Path = ".") -> list[GitRemote]:
    return discover_remotes(repo)


def remote_urls(repo: str | Path, remote: str) -> dict[str, list[str]]:
    if not remote or remote.startswith("-"):
        raise DevflowError(IDENTITY_MISMATCH, "invalid remote name", {})
    fetch = _run_git(repo, ["remote", "get-url", "--all", remote], check=False)
    push = _run_git(repo, ["remote", "get-url", "--push", "--all", remote], check=False)
    if fetch.returncode or push.returncode:
        raise DevflowError(IDENTITY_MISMATCH, "remote is missing or unreadable", {"remote": remote})
    fetch_urls = [line for line in _decode(fetch.stdout, "fetch_urls").splitlines() if line]
    push_urls = [line for line in _decode(push.stdout, "push_urls").splitlines() if line]
    if not fetch_urls or not push_urls:
        raise DevflowError(IDENTITY_MISMATCH, "remote fetch/push URL is empty", {"remote": remote})
    return {
        "fetch_urls": [sanitize_remote_url(url) for url in fetch_urls],
        "push_urls": [sanitize_remote_url(url) for url in push_urls],
    }


def _url_identity(url: str) -> tuple[str | None, str | None, str | None]:
    host, owner, name = parse_remote_url(url)
    if owner and name:
        return host, owner, name.removesuffix(".git")
    parsed = urlparse(url)
    if parsed.scheme and parsed.hostname:
        parts = [part for part in parsed.path.split("/") if part]
        if len(parts) >= 2:
            return parsed.hostname, parts[-2], parts[-1].removesuffix(".git")
    return host, owner, name


def verify_remote_identity(
    repo: str | Path,
    remote: str,
    expected_full_name: str,
    *,
    push: bool = False,
    allow_local_remote: bool = False,
) -> dict[str, Any]:
    urls = remote_urls(repo, remote)
    chosen = urls["push_urls"] if push else urls["fetch_urls"]
    if len(chosen) != 1:
        raise DevflowError(IDENTITY_MISMATCH, "multiple remote URLs are ambiguous", {"remote": remote, "count": len(chosen)})
    url = chosen[0]
    parsed = urlparse(url)
    is_local = parsed.scheme == "file" or (parsed.scheme == "" and (url.startswith(("/", "./", "../")) or url.startswith(".")))
    if is_local:
        if not allow_local_remote:
            raise DevflowError(IDENTITY_MISMATCH, "local file remote is not a verified GitHub target", {"remote": remote, "url": url})
        return {"remote": remote, "url": url, "kind": "local", "full_name": None, "host": None, "identity_verified": False}
    host, owner, name = _url_identity(url)
    actual = "%s/%s" % (owner, name) if owner and name else None
    if host is None or host.casefold() != "github.com" or actual is None or actual.casefold() != expected_full_name.casefold():
        raise DevflowError(IDENTITY_MISMATCH, "remote URL does not match configured GitHub repository", {"remote": remote, "url": url, "expected": expected_full_name, "actual": actual, "host": host})
    return {"remote": remote, "url": url, "kind": "github", "full_name": actual, "host": host, "identity_verified": True}


def remote_head(repo: str | Path, remote: str, branch: str) -> str | None:
    if not remote or remote.startswith("-") or re.search(r"\s", remote):
        raise DevflowError(IDENTITY_MISMATCH, "invalid remote name", {"remote": remote})
    if not branch or branch.startswith("-") or ".." in branch or branch.startswith("/") or branch.endswith("/"):
        raise DevflowError(PATH_INVALID, "invalid branch name", {"branch": branch})
    ref = "refs/heads/%s" % branch
    result = _run_git(repo, ["ls-remote", "--heads", remote, ref], check=False)
    if result.returncode:
        raise DevflowError(REMOTE_OBJECTS_UNREADABLE, "remote ref query failed", {"remote": remote, "ref": ref, "stderr": redact_text(_decode(result.stderr, "stderr")[:1000])})
    rows = [line.split() for line in _decode(result.stdout, "ls_remote").splitlines() if line.strip()]
    if not rows:
        return None
    if len(rows) != 1 or len(rows[0]) != 2 or rows[0][1] != ref or not SHA_RE.fullmatch(rows[0][0]):
        raise DevflowError(REMOTE_OBJECTS_UNREADABLE, "remote ref query returned invalid or ambiguous result", {"ref": ref})
    return rows[0][0]


def expected_remote_head_matches(expected: str | None, observed: str | None) -> dict[str, Any]:
    if expected != observed:
        raise DevflowError(REMOTE_HEAD_CHANGED, "remote head differs from expected revision", {"expected_remote_head": expected, "pre_push_observed_head": observed})
    return {"expected_remote_head": expected, "pre_push_observed_head": observed, "matches": True}


def outgoing_commits(repo: str | Path, base: str, head: str, *, max_commits: int = 500) -> list[str]:
    for value, label in ((base, "base"), (head, "head")):
        if not SHA_RE.fullmatch(value):
            raise DevflowError(PATH_INVALID, "outgoing-range endpoints must be full object IDs", {"field": label})
        if object_type(repo, value) == "missing":
            raise DevflowError(CAPABILITY_MISSING, "outgoing-range endpoint is not available locally", {"field": label})
    result = _run_git(repo, ["rev-list", "--reverse", "%s..%s" % (base, head)])
    commits = [line for line in _decode(result.stdout, "rev_list").splitlines() if line]
    if len(commits) > max_commits:
        raise DevflowError(CAPABILITY_MISSING, "outgoing commit range exceeds inspection limit", {"count": len(commits), "max": max_commits})
    if any(not SHA_RE.fullmatch(sha) for sha in commits):
        raise DevflowError(CAPABILITY_MISSING, "git returned invalid commit ID", {})
    return commits


def commit_paths(repo: str | Path, commit: str) -> list[dict[str, str]]:
    if not SHA_RE.fullmatch(commit):
        raise DevflowError(PATH_INVALID, "commit must be a full object ID", {})
    result = _run_git(repo, ["diff-tree", "--root", "--no-commit-id", "--name-status", "-r", "-z", "--no-renames", commit])
    fields = result.stdout.split(b"\x00")
    rows: list[dict[str, str]] = []
    index = 0
    while index < len(fields):
        status = fields[index].decode("ascii", errors="replace")
        index += 1
        if not status:
            continue
        if index >= len(fields):
            raise DevflowError(CAPABILITY_MISSING, "commit path record incomplete", {})
        rows.append({"status": status, "path": _decode(fields[index], "commit.path")})
        index += 1
    return rows


def object_type(repo: str | Path, sha: str) -> str:
    if not SHA_RE.fullmatch(sha):
        raise DevflowError(PATH_INVALID, "object ID must be full", {})
    result = _run_git(repo, ["cat-file", "-t", sha], check=False)
    if result.returncode:
        return "missing"
    return _decode(result.stdout, "object_type").strip()


def resolve_ref(repo: str | Path, ref: str) -> str | None:
    if not isinstance(ref, str) or not ref.startswith("refs/") or re.search(r"\s", ref):
        raise DevflowError(PATH_INVALID, "a full ref name is required", {"ref": ref})
    result = _run_git(repo, ["rev-parse", "--verify", "--quiet", ref], check=False)
    if result.returncode:
        return None
    value = _decode(result.stdout, "ref_sha").strip()
    if not SHA_RE.fullmatch(value):
        raise DevflowError(CAPABILITY_MISSING, "git returned an invalid ref object ID", {"ref": ref})
    return value


def path_at_commit(repo: str | Path, sha: str, repo_path: str) -> dict[str, Any]:
    if not SHA_RE.fullmatch(sha):
        raise DevflowError(PATH_INVALID, "commit ID must be full", {})
    validate_repo_relative_path(repo_path)
    result = _run_git(repo, ["cat-file", "-t", "%s:%s" % (sha, repo_path)], check=False)
    if result.returncode:
        return {"object_local": False, "path_resolves_at_sha": False, "type": None}
    kind = _decode(result.stdout, "path_type").strip()
    if kind not in {"blob", "tree"}:
        raise DevflowError(CAPABILITY_MISSING, "unexpected object type for document path", {"path": repo_path, "type": kind})
    return {"object_local": True, "path_resolves_at_sha": True, "type": kind}


def ref_contains_commit(repo: str | Path, ref_sha: str, commit_sha: str) -> bool:
    if not SHA_RE.fullmatch(ref_sha) or not SHA_RE.fullmatch(commit_sha):
        raise DevflowError(PATH_INVALID, "commit IDs must be full", {})
    if object_type(repo, ref_sha) == "missing" or object_type(repo, commit_sha) == "missing":
        raise DevflowError(REMOTE_OBJECTS_UNREADABLE, "cannot prove ref containment without local objects", {})
    result = _run_git(repo, ["merge-base", "--is-ancestor", commit_sha, ref_sha], check=False)
    if result.returncode == 0:
        return True
    if result.returncode == 1:
        return False
    raise DevflowError(CAPABILITY_MISSING, "cannot determine remote-ref containment", {"returncode": result.returncode})


def is_ancestor(repo: str | Path, ancestor_sha: str, descendant_sha: str) -> bool:
    if not SHA_RE.fullmatch(ancestor_sha) or not SHA_RE.fullmatch(descendant_sha):
        raise DevflowError(PATH_INVALID, "commit IDs must be full", {})
    result = _run_git(repo, ["merge-base", "--is-ancestor", ancestor_sha, descendant_sha], check=False)
    if result.returncode == 0:
        return True
    if result.returncode == 1:
        return False
    raise DevflowError(CAPABILITY_MISSING, "cannot determine commit ancestry", {"returncode": result.returncode})


def manifest_path_from_locator(repo: str | Path, locator_sha: str, locator_path: str) -> str | None:
    validate_repo_relative_path(locator_path)
    resolved = path_at_commit(repo, locator_sha, locator_path)
    if not resolved["path_resolves_at_sha"]:
        return None
    if resolved.get("type") != "blob":
        raise DevflowError(MANIFEST_PATH_UNKNOWN, "manifest locator path is not a file", {})
    result = _run_git(repo, ["show", "%s:%s" % (locator_sha, locator_path)])
    if len(result.stdout) > 2048:
        raise DevflowError(MANIFEST_PATH_UNKNOWN, "manifest locator exceeds size limit", {})
    text = _decode(result.stdout, "manifest_locator")
    if text.endswith("\n"):
        text = text[:-1]
    if not text or "\n" in text or "\r" in text:
        raise DevflowError(MANIFEST_PATH_UNKNOWN, "manifest locator must contain exactly one path", {})
    validate_repo_relative_path(text)
    return text


def ls_remote_heads(repo: str | Path, remote: str) -> list[dict[str, str]]:
    if not remote or remote.startswith("-") or re.search(r"\s", remote):
        raise DevflowError(IDENTITY_MISMATCH, "invalid remote name", {"remote": remote})
    result = _run_git(repo, ["ls-remote", "--heads", remote], check=False)
    if result.returncode:
        raise DevflowError(REMOTE_OBJECTS_UNREADABLE, "remote branch listing failed", {"remote": remote})
    heads: list[dict[str, str]] = []
    for line in _decode(result.stdout, "ls_remote_heads").splitlines():
        parts = line.split()
        if len(parts) != 2 or not SHA_RE.fullmatch(parts[0]):
            raise DevflowError(REMOTE_OBJECTS_UNREADABLE, "invalid ls-remote record", {})
        if parts[1].startswith("refs/heads/"):
            heads.append({"sha": parts[0], "ref": parts[1], "branch": parts[1][len("refs/heads/"):]})
    return heads


def discover_task_branches(
    repo: str | Path,
    remote: str,
    issue_number: int,
    branch_pattern: str,
    explicit_branches: Sequence[str] = (),
) -> list[dict[str, str]]:
    heads = ls_remote_heads(repo, remote)
    marker = "<issue-number>"
    if branch_pattern.count(marker) != 1:
        raise DevflowError(PATH_INVALID, "branch pattern must contain exactly one <issue-number> marker", {})
    if branch_pattern.count("<slug>") > 1 or any(
        token in branch_pattern.replace(marker, "").replace("<slug>", "")
        for token in "<>*?[]"
    ):
        raise DevflowError(PATH_INVALID, "branch pattern contains unsupported syntax", {})
    issue_text = str(issue_number)
    expression = re.escape(branch_pattern)
    expression = expression.replace(re.escape(marker), re.escape(issue_text))
    expression = expression.replace(re.escape("<slug>"), r"[A-Za-z0-9._-]+")
    matcher = re.compile(expression + r"\Z")
    candidates = []
    for item in heads:
        branch = item["branch"]
        if matcher.match(branch) or branch in explicit_branches:
            candidates.append(item)
    unique = {item["branch"]: item for item in candidates}
    return sorted(unique.values(), key=lambda item: item["branch"])


def last_commit_touching(repo: str | Path, ref: str, repo_path: str) -> str | None:
    if ref.startswith("-") or not (SHA_RE.fullmatch(ref) or re.fullmatch(r"refs/[A-Za-z0-9._/-]+|[A-Za-z0-9._/-]+", ref)):
        raise DevflowError(PATH_INVALID, "invalid ref for manifest history", {"ref": ref})
    validate_repo_relative_path(repo_path)
    result = _run_git(repo, ["log", "-1", "--format=%H", ref, "--", repo_path], check=False)
    if result.returncode:
        return None
    value = _decode(result.stdout, "last_commit").strip()
    if not value:
        return None
    if not SHA_RE.fullmatch(value):
        raise DevflowError(CAPABILITY_MISSING, "git returned invalid manifest commit", {})
    return value


def discover_manifest_path(
    repo: str | Path,
    tip_sha: str,
    docs_root: str,
    issue_number: int,
    *,
    explicit_manifest: str | None = None,
    max_history: int = MAX_MANIFEST_HISTORY_COMMITS,
) -> dict[str, Any]:
    root = validate_repo_relative_path(docs_root)
    base = "%s/%d" % (root.rstrip("/"), issue_number)
    locator_path = base + "/manifest.path"
    default_path = base + "/manifest.json"
    if explicit_manifest:
        explicit = validate_repo_relative_path(explicit_manifest)
        return {"path": explicit, "source": "explicit", "commit": tip_sha, "historical": False}
    if object_type(repo, tip_sha) != "commit":
        raise DevflowError(PATH_INVALID, "manifest discovery requires a locally available commit", {"tip": tip_sha})
    located = manifest_path_from_locator(repo, tip_sha, locator_path)
    if located:
        return {"path": located, "source": "locator", "commit": tip_sha, "historical": False}
    if path_at_commit(repo, tip_sha, default_path)["path_resolves_at_sha"]:
        return {"path": default_path, "source": "default", "commit": tip_sha, "historical": False}

    result = _run_git(repo, ["log", "--format=%H", "-n", str(max_history + 1), tip_sha, "--", locator_path, default_path])
    commits = [line for line in _decode(result.stdout, "manifest_history").splitlines() if line]
    if len(commits) > max_history:
        return {"path": None, "source": "bounded_history_exhausted", "commit": None, "historical": False}
    for commit in commits:
        located = manifest_path_from_locator(repo, commit, locator_path)
        if located:
            return {"path": located, "source": "historical_locator", "commit": commit, "historical": True}
        if path_at_commit(repo, commit, default_path)["path_resolves_at_sha"]:
            return {"path": default_path, "source": "historical_default", "commit": commit, "historical": True}
    if len(commits) >= max_history:
        return {"path": None, "source": "bounded_history_exhausted", "commit": None, "historical": False}
    raise DevflowError(MANIFEST_PATH_UNKNOWN, "manifest path could not be discovered", {"default": default_path, "locator": locator_path, "searched_commits": len(commits)})
