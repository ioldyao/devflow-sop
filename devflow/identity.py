"""Repository identity resolution.

The local worktree and the target GitHub repository are distinct. Writes are
never authorized from `origin` alone; config or an explicit target must select
the repository. Remote URLs are sanitized before output.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .config import ConfigResult
from .errors import GIT_MISSING, IDENTITY_MISMATCH, TARGET_REQUIRED, DevflowError
from .redact import sanitize_remote_url
from .transport import Transport

OWNER_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


@dataclass
class GitRemote:
    name: str
    url: str
    host: str | None
    owner: str | None
    repo: str | None
    is_origin: bool = False
    is_upstream: bool = False
    url_redacted: bool = False

    @property
    def full_name(self) -> str | None:
        if self.owner and self.repo:
            return "%s/%s" % (self.owner, self.repo)
        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "url": self.url,
            "url_redacted": self.url_redacted,
            "host": self.host,
            "owner": self.owner,
            "repo": self.repo,
            "full_name": self.full_name,
            "is_origin": self.is_origin,
            "is_upstream": self.is_upstream,
        }


@dataclass
class Target:
    full_name: str
    repository_id: str | None
    source: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "full_name": self.full_name,
            "repository_id": self.repository_id,
            "source": self.source,
        }


@dataclass
class IdentityResult:
    repo_root: str
    target: Target
    repository: dict[str, Any]
    remotes: list[GitRemote]
    origin: GitRemote | None
    upstream: GitRemote | None
    fork: bool
    warnings: list[str]
    policy_match: bool = False
    policy_mismatch: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "repo_root": self.repo_root,
            "target": self.target.to_dict(),
            "repository": self.repository,
            "remotes": [remote.to_dict() for remote in self.remotes],
            "origin": self.origin.to_dict() if self.origin else None,
            "upstream": self.upstream.to_dict() if self.upstream else None,
            "fork": self.fork,
            "policy_match": self.policy_match,
            "policy_mismatch": self.policy_mismatch,
            "warnings": self.warnings,
        }


def parse_remote_url(url: str) -> tuple[str | None, str | None, str | None]:
    value = url.strip()
    if value.endswith(".git"):
        value = value[:-4]
    value = value.rstrip("/")
    if not value:
        return None, None, None

    if "://" in value:
        parsed = urlparse(value.replace("git+ssh://", "ssh://", 1))
        host = parsed.hostname
        parts = [part for part in parsed.path.split("/") if part]
        if len(parts) >= 2:
            return host, parts[0], parts[1]
        return host, None, None

    if value.startswith("git@") or re.match(r"^[^/:]+:[^/]", value):
        left, right = value.split(":", 1)
        host = left.split("@")[-1]
        parts = [part for part in right.split("/") if part]
        if len(parts) >= 2:
            return host, parts[0], parts[1]
        return host, None, None

    return None, None, None


def discover_remotes(repo_root: str | Path = ".") -> list[GitRemote]:
    root = str(repo_root)
    try:
        proc = subprocess.run(
            ["git", "-C", root, "remote", "-v"],
            capture_output=True,
            text=True,
            check=False,
            shell=False,
        )
    except FileNotFoundError as exc:
        raise DevflowError(GIT_MISSING, "git CLI is not installed", {}) from exc
    if proc.returncode != 0:
        raise DevflowError(GIT_MISSING, "not a git worktree or no remotes", {"repo_root": root})
    by_name: dict[str, GitRemote] = {}
    for line in proc.stdout.splitlines():
        fields = line.split()
        if len(fields) < 3:
            continue
        name, raw_url, kind = fields[0], fields[1], fields[2].strip("()")
        if kind != "fetch" and name in by_name:
            continue
        host, owner, repo = parse_remote_url(raw_url)
        safe_url = sanitize_remote_url(raw_url)
        by_name[name] = GitRemote(
            name=name,
            url=safe_url,
            host=host,
            owner=owner,
            repo=repo,
            is_origin=name == "origin",
            is_upstream=name == "upstream",
            url_redacted=safe_url != raw_url,
        )
    return list(by_name.values())


def resolve_target(config: ConfigResult, explicit_repo: str | None = None) -> Target:
    if explicit_repo:
        if not OWNER_REPO_RE.match(explicit_repo):
            raise DevflowError(TARGET_REQUIRED, "explicit repository must be owner/name", {"repo": explicit_repo})
        return Target(full_name=explicit_repo, repository_id=None, source="explicit")
    if config.valid and config.effective:
        repository = config.effective["repository"]
        return Target(
            full_name=repository["full_name"],
            repository_id=str(repository["id"]),
            source="config",
        )
    raise DevflowError(TARGET_REQUIRED, "no target repository selected", {"config_path": config.path})


def _repository_payload(transport: Transport, target: Target) -> dict[str, Any]:
    if target.repository_id and str(target.repository_id).isdigit():
        data = transport.rest_get("/repositories/%s" % target.repository_id)
        if not isinstance(data, dict):
            raise DevflowError(IDENTITY_MISMATCH, "repository lookup returned a non-object", {"target": target.to_dict()})
        return {
            "id": data.get("node_id") or data.get("id"),
            "node_id": data.get("node_id"),
            "database_id": data.get("id"),
            "full_name": data.get("full_name"),
            "default_branch": data.get("default_branch"),
            "visibility": data.get("visibility"),
            "has_issues": data.get("has_issues", True),
            "permissions": data.get("permissions") if isinstance(data.get("permissions"), dict) else None,
        }
    if target.repository_id:
        data = transport.repository_node(target.repository_id)
        node = data.get("node")
        if not isinstance(node, dict):
            raise DevflowError(IDENTITY_MISMATCH, "repository node lookup failed", {"target": target.to_dict()})
        return {
            "id": node.get("id"),
            "node_id": node.get("id"),
            "database_id": node.get("databaseId"),
            "full_name": node.get("nameWithOwner"),
            "default_branch": (node.get("defaultBranchRef") or {}).get("name"),
            "visibility": node.get("visibility"),
            "has_issues": node.get("hasIssuesEnabled", True),
            "permissions": None,
        }
    data = transport.rest_get("/repos/%s" % target.full_name)
    if not isinstance(data, dict):
        raise DevflowError(IDENTITY_MISMATCH, "repository lookup returned a non-object", {"target": target.to_dict()})
    return {
        "id": data.get("node_id") or data.get("id"),
        "node_id": data.get("node_id"),
        "database_id": data.get("id"),
        "full_name": data.get("full_name"),
        "default_branch": data.get("default_branch"),
        "visibility": data.get("visibility"),
        "has_issues": data.get("has_issues", True),
        "permissions": data.get("permissions") if isinstance(data.get("permissions"), dict) else None,
    }


def resolve_identity(
    transport: Transport,
    config: ConfigResult,
    repo_root: str | Path = ".",
    explicit_repo: str | None = None,
    remotes: list[GitRemote] | None = None,
) -> IdentityResult:
    warnings: list[str] = []
    if remotes is None:
        try:
            remotes = discover_remotes(repo_root)
        except DevflowError as exc:
            remotes = []
            warnings.append("git remote discovery failed: %s" % exc.code)
    if not remotes:
        warnings.append("no git remotes discovered")

    target = resolve_target(config, explicit_repo)
    repository = _repository_payload(transport, target)
    repository_id = repository.get("id")
    full_name = repository.get("full_name")
    if repository_id is None or not isinstance(full_name, str):
        raise DevflowError(IDENTITY_MISMATCH, "repository payload lacks id/full_name", {"target": target.to_dict()})

    actual_ids = {str(repository_id)}
    if repository.get("database_id") is not None:
        actual_ids.add(str(repository["database_id"]))

    if target.repository_id and str(target.repository_id) not in actual_ids:
        raise DevflowError(
            IDENTITY_MISMATCH,
            "repository ID does not match target",
            {"target": target.to_dict(), "actual_ids": sorted(actual_ids)},
        )

    policy_match = False
    policy_mismatch: dict[str, Any] | None = None
    if config.valid and config.effective:
        configured = config.effective["repository"]
        if str(configured["id"]) in actual_ids:
            policy_match = True
        else:
            policy_mismatch = {
                "code": "POLICY_REPOSITORY_MISMATCH",
                "configured_id": configured["id"],
                "configured_full_name": configured["full_name"],
                "actual_ids": sorted(actual_ids),
                "actual_full_name": full_name,
            }
            if target.source == "config":
                raise DevflowError(IDENTITY_MISMATCH, "configured repository ID does not match target", policy_mismatch)
            warnings.append("explicit target differs from configured project policy")
        if full_name.lower() != str(configured["full_name"]).lower():
            if target.source == "explicit":
                warnings.append("explicit target overrides configured repository name")
            else:
                warnings.append(
                    "repository full name changed from %s to %s; update config with authorization"
                    % (configured["full_name"], full_name)
                )
    else:
        policy_mismatch = {
            "code": "POLICY_UNAVAILABLE",
            "message": "configuration is invalid or unavailable",
            "config_path": config.path,
        }

    target = replace(target, full_name=full_name)

    origin = next((remote for remote in remotes if remote.is_origin), None)
    upstream = next((remote for remote in remotes if remote.is_upstream), None)
    fork = bool(origin and upstream and origin.full_name and upstream.full_name and origin.full_name != upstream.full_name)

    for remote in remotes:
        if remote.owner is None and remote.url:
            warnings.append("cannot parse remote %s" % remote.name)

    return IdentityResult(
        repo_root=str(Path(repo_root)),
        target=target,
        repository={
            "id": repository_id,
            "node_id": repository.get("node_id"),
            "database_id": repository.get("database_id"),
            "full_name": full_name,
            "default_branch": repository.get("default_branch"),
            "visibility": repository.get("visibility"),
            "has_issues": repository.get("has_issues", True),
            "permissions": repository.get("permissions"),
        },
        remotes=remotes,
        origin=origin,
        upstream=upstream,
        fork=fork,
        warnings=warnings,
        policy_match=policy_match,
        policy_mismatch=policy_mismatch,
    )
