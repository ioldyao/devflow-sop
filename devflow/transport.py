"""Minimal read-only GitHub transport over the `gh` CLI.

Only GET REST calls and a fixed allowlist of read-only GraphQL operations are
exposed. There is deliberately no arbitrary GraphQL document input, no write
method, no second auth path, and no local queue.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol

from .errors import (
    AUTH_MISSING,
    GH_API_ERROR,
    GH_MISSING,
    NOT_FOUND,
    OFFLINE,
    PARSE_ERROR,
    PERMISSION_DENIED,
    RATE_LIMITED,
    READ_ONLY_VIOLATION,
    TEMPORARILY_UNAVAILABLE,
    DevflowError,
)
from .redact import redact_text

ACCEPT_HEADER = "Accept: application/vnd.github+json"

GRAPHQL_QUERIES = {
    "issue_fields": """
query($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) {
    issueFields(first: 100) { totalCount }
  }
}
""".strip(),
    "projects": """
query($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) {
    projectsV2(first: 1) { totalCount }
  }
}
""".strip(),
    "repository_node": """
query($id: ID!) {
  node(id: $id) {
    ... on Repository {
      id
      databaseId
      nameWithOwner
      visibility
      hasIssuesEnabled
      defaultBranchRef { name }
    }
  }
}
""".strip(),
    "issue_closing_prs": """
query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) {
    issue(number: $number) {
      number
      closedByPullRequestsReferences(first: 20) {
        totalCount
        pageInfo { hasNextPage }
        nodes {
          number
          url
          repository { nameWithOwner }
        }
      }
    }
  }
}
""".strip(),
    "pull_request_review_decision": """
query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) {
    pullRequest(number: $number) {
      reviewDecision
    }
  }
}
""".strip(),
}


GRAPHQL_OPERATIONS = {
    "issue_fields": {
        "variables": {"owner": str, "name": str},
        "required": {"owner", "name"},
    },
    "projects": {
        "variables": {"owner": str, "name": str},
        "required": {"owner", "name"},
    },
    "repository_node": {
        "variables": {"id": str},
        "required": {"id"},
    },
    "issue_closing_prs": {
        "variables": {"owner": str, "name": str, "number": int},
        "required": {"owner", "name", "number"},
    },
    "pull_request_review_decision": {
        "variables": {"owner": str, "name": str, "number": int},
        "required": {"owner", "name", "number"},
    },
}


@dataclass
class Paginated:
    items: list[Any]
    pages: int
    complete: bool
    truncated: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "items": self.items,
            "pages": self.pages,
            "complete": self.complete,
            "truncated": self.truncated,
        }


@dataclass
class AuthEvidence:
    method: str
    actor: str | None
    scopes: list[str] = field(default_factory=list)
    source: str = "gh auth status"

    def to_dict(self) -> dict[str, Any]:
        return {
            "method": self.method,
            "actor": self.actor,
            "scopes": self.scopes,
            "source": self.source,
        }


class Transport(Protocol):
    def rest_get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        ...

    def rest_list(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        max_pages: int = 10,
        per_page: int = 100,
    ) -> Paginated:
        ...

    def auth_evidence(self) -> AuthEvidence:
        ...

    def issue_fields(self, owner: str, name: str) -> dict[str, Any]:
        ...

    def projects(self, owner: str, name: str) -> dict[str, Any]:
        ...

    def repository_node(self, node_id: str) -> dict[str, Any]:
        ...

    def issue_closing_prs(self, owner: str, name: str, number: int) -> dict[str, Any]:
        ...

    def pull_request_review_decision(self, owner: str, name: str, number: int) -> str | None:
        ...


def paginate_pages(
    fetch_page: Callable[[int, int], list[Any]],
    max_pages: int = 10,
    per_page: int = 100,
) -> Paginated:
    if max_pages < 1:
        raise ValueError("max_pages must be >= 1")
    if per_page < 1 or per_page > 100:
        raise ValueError("per_page must be between 1 and 100")
    items: list[Any] = []
    pages = 0
    for page in range(1, max_pages + 1):
        batch = fetch_page(page, per_page)
        if not isinstance(batch, list):
            raise DevflowError(PARSE_ERROR, "paginated endpoint did not return a list", {"page": page})
        items.extend(batch)
        pages = page
        if len(batch) < per_page:
            return Paginated(items=items, pages=pages, complete=True, truncated=False)
    return Paginated(items=items, pages=pages, complete=False, truncated=True)


def parse_auth_status(text: str) -> AuthEvidence:
    actor = None
    scopes: list[str] = []
    method = "unknown"
    account_match = re.search(r"Logged in to \S+ account ([^\s]+)", text)
    if account_match:
        actor = account_match.group(1)
    scopes_match = re.search(r"Token scopes:\s*(.+)", text)
    if scopes_match:
        scopes = re.findall(r"'([^']+)'", scopes_match.group(1))
    prefix_match = re.search(r"Token:\s+([a-z]{2,4}_)", text)
    if prefix_match:
        prefix = prefix_match.group(1)
        method = {
            "gho_": "oauth",
            "ghp_": "classic_pat",
            "ghs_": "github_app",
            "ghu_": "user_to_server",
        }.get(prefix, "unknown")
    if method == "unknown" and os.environ.get("GITHUB_ACTIONS") and os.environ.get("GITHUB_TOKEN"):
        method = "actions_token"
    return AuthEvidence(method=method, actor=actor, scopes=scopes)


def classify_failure(stderr: str, stdout: str = "", returncode: int | None = None) -> DevflowError:
    text = (stderr or "") + "\n" + (stdout or "")
    match = re.search(r"HTTP\s+(\d{3})", text)
    status = int(match.group(1)) if match else None
    low = text.lower()
    detail: dict[str, Any] = {"status": status, "returncode": returncode}
    if status == 401:
        return DevflowError(AUTH_MISSING, "GitHub authentication is missing or invalid", detail)
    if status == 403:
        if "rate limit" in low or "abuse" in low:
            return DevflowError(RATE_LIMITED, "GitHub API rate limit reached", detail)
        return DevflowError(PERMISSION_DENIED, "GitHub permission denied", detail)
    if status == 404:
        return DevflowError(NOT_FOUND, "GitHub resource not found", detail)
    if status == 429:
        return DevflowError(RATE_LIMITED, "GitHub API rate limit reached", detail)
    if status is not None and 500 <= status <= 599:
        return DevflowError(TEMPORARILY_UNAVAILABLE, "GitHub API is temporarily unavailable", detail)
    if "could not resolve host" in low or "connection refused" in low or "timed out" in low:
        return DevflowError(OFFLINE, "GitHub API is unreachable", detail)
    return DevflowError(
        GH_API_ERROR,
        "gh api failed",
        {"status": status, "returncode": returncode, "error_class": "unclassified"},
    )


def _graphql_error(errors: list[dict[str, Any]]) -> DevflowError:
    first = errors[0] if errors else {}
    kind = str(first.get("type") or "")
    message = redact_text(str(first.get("message") or "GraphQL error"))[:500]
    if kind == "INSUFFICIENT_SCOPES" or "scope" in message.lower() or "not been granted" in message.lower():
        return DevflowError(AUTH_MISSING, "GraphQL permission denied", {"type": kind, "message": message})
    if kind == "NOT_FOUND":
        return DevflowError(NOT_FOUND, "GraphQL resource not found", {"type": kind, "message": message})
    return DevflowError(GH_API_ERROR, "GraphQL query failed", {"type": kind, "message": message})


def validate_graphql_variables(operation: str, variables: Any) -> None:
    if operation not in GRAPHQL_OPERATIONS:
        raise DevflowError(
            READ_ONLY_VIOLATION,
            "GraphQL operation is not allowlisted",
            {"operation": operation},
        )
    if not isinstance(variables, dict):
        raise DevflowError(READ_ONLY_VIOLATION, "GraphQL variables must be an object", {"operation": operation})
    spec = GRAPHQL_OPERATIONS[operation]
    allowed = set(spec["variables"])
    required = set(spec["required"])
    extra = sorted(set(variables) - allowed)
    missing = sorted(required - set(variables))
    if extra or missing:
        raise DevflowError(
            READ_ONLY_VIOLATION,
            "GraphQL variables do not match the fixed operation contract",
            {"operation": operation, "extra": extra, "missing": missing},
        )
    for name, expected in spec["variables"].items():
        value = variables[name]
        if expected is str:
            if not isinstance(value, str) or not value.strip():
                raise DevflowError(
                    READ_ONLY_VIOLATION,
                    "GraphQL variable has the wrong type",
                    {"operation": operation, "variable": name, "expected": "string"},
                )
        elif expected is int:
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise DevflowError(
                    READ_ONLY_VIOLATION,
                    "GraphQL variable has the wrong type",
                    {"operation": operation, "variable": name, "expected": "positive integer"},
                )


def build_graphql_args(binary: str, operation: str, variables: dict[str, Any]) -> list[str]:
    validate_graphql_variables(operation, variables)
    args = [binary, "api", "graphql", "--header", ACCEPT_HEADER, "-f", "query=%s" % GRAPHQL_QUERIES[operation]]
    for key, value in variables.items():
        flag = "-F" if isinstance(value, (int, bool)) else "-f"
        args.extend([flag, "%s=%s" % (key, value)])
    return args


class GhTransport:
    def __init__(self, binary: str = "gh", timeout: int = 30):
        self.binary = binary
        self.timeout = timeout

    def _run(self, args: list[str]) -> subprocess.CompletedProcess[str]:
        try:
            return subprocess.run(
                args,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                check=False,
                shell=False,
            )
        except FileNotFoundError as exc:
            raise DevflowError(GH_MISSING, "gh CLI is not installed", {"binary": self.binary}) from exc
        except subprocess.TimeoutExpired as exc:
            raise DevflowError(TEMPORARILY_UNAVAILABLE, "gh api timed out", {"timeout": self.timeout}) from exc

    def rest_get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        if not path.startswith("/"):
            raise DevflowError(PARSE_ERROR, "REST path must start with /", {"path": path})
        args = [self.binary, "api", path, "--method", "GET", "--header", ACCEPT_HEADER]
        for key, value in (params or {}).items():
            if value is None:
                continue
            if isinstance(value, bool):
                value = "true" if value else "false"
            args.extend(["-f", "%s=%s" % (key, value)])
        proc = self._run(args)
        if proc.returncode != 0:
            raise classify_failure(proc.stderr, proc.stdout, proc.returncode)
        if not proc.stdout.strip():
            return None
        try:
            return json.loads(proc.stdout)
        except json.JSONDecodeError as exc:
            raise DevflowError(PARSE_ERROR, "gh api returned invalid JSON", {"path": path}) from exc

    def rest_list(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        max_pages: int = 10,
        per_page: int = 100,
    ) -> Paginated:
        def fetch(page: int, size: int) -> list[Any]:
            query = dict(params or {})
            query["page"] = page
            query["per_page"] = size
            return self.rest_get(path, query)

        return paginate_pages(fetch, max_pages=max_pages, per_page=per_page)

    def _graphql_operation(self, operation: str, variables: dict[str, Any]) -> dict[str, Any]:
        args = build_graphql_args(self.binary, operation, variables)
        proc = self._run(args)
        payload: Any = None
        if proc.stdout.strip():
            try:
                payload = json.loads(proc.stdout)
            except json.JSONDecodeError:
                payload = None
        if isinstance(payload, dict) and payload.get("errors"):
            raise _graphql_error(payload["errors"])
        if proc.returncode != 0:
            raise classify_failure(proc.stderr, proc.stdout, proc.returncode)
        if not isinstance(payload, dict):
            raise DevflowError(PARSE_ERROR, "gh api graphql returned invalid JSON", {})
        data = payload.get("data")
        if not isinstance(data, dict):
            raise DevflowError(PARSE_ERROR, "gh api graphql returned no data object", {})
        return data

    def issue_fields(self, owner: str, name: str) -> dict[str, Any]:
        return self._graphql_operation("issue_fields", {"owner": owner, "name": name})

    def projects(self, owner: str, name: str) -> dict[str, Any]:
        return self._graphql_operation("projects", {"owner": owner, "name": name})

    def repository_node(self, node_id: str) -> dict[str, Any]:
        return self._graphql_operation("repository_node", {"id": node_id})

    def issue_closing_prs(self, owner: str, name: str, number: int) -> dict[str, Any]:
        data = self._graphql_operation(
            "issue_closing_prs", {"owner": owner, "name": name, "number": number}
        )
        issue = (data.get("repository") or {}).get("issue") or {}
        connection = issue.get("closedByPullRequestsReferences") or {}
        nodes = connection.get("nodes") or []
        if not isinstance(nodes, list):
            raise DevflowError(PARSE_ERROR, "issue_closing_prs nodes missing", {})
        total_count = connection.get("totalCount")
        has_next = bool((connection.get("pageInfo") or {}).get("hasNextPage"))
        complete = not has_next and (not isinstance(total_count, int) or len(nodes) >= total_count)
        return {
            "nodes": nodes,
            "total_count": total_count if isinstance(total_count, int) else None,
            "complete": complete,
            "truncated": not complete,
        }

    def pull_request_review_decision(self, owner: str, name: str, number: int) -> str | None:
        data = self._graphql_operation(
            "pull_request_review_decision", {"owner": owner, "name": name, "number": number}
        )
        pull = (data.get("repository") or {}).get("pullRequest") or {}
        decision = pull.get("reviewDecision")
        return decision if isinstance(decision, str) else None

    def auth_evidence(self) -> AuthEvidence:
        proc = self._run([self.binary, "auth", "status"])
        if proc.returncode != 0:
            low = (proc.stderr + proc.stdout).lower()
            if "not logged" in low or "no oauth token" in low:
                raise DevflowError(AUTH_MISSING, "gh is not authenticated", {})
            raise classify_failure(proc.stderr, proc.stdout, proc.returncode)
        return parse_auth_status(proc.stdout + "\n" + proc.stderr)
