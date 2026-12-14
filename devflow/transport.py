"""Minimal GitHub transport over the `gh` CLI.

Reads use GET REST calls and a fixed allowlist of read-only GraphQL
operations. Writes are limited to explicit, parameter-validated methods for
issue metadata, labels, field values, sub-issues, and dependencies. There is
deliberately no arbitrary GraphQL document input, no generic public write
path, no second auth path, and no local queue.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol
from urllib.parse import quote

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
    RESULT_UNKNOWN,
    TEMPORARILY_UNAVAILABLE,
    DevflowError,
)
from .redact import redact_text

ACCEPT_HEADER = "Accept: application/vnd.github+json"

GRAPHQL_QUERIES = {
    "issue_fields": """
query($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) {
    issueFields(first: 100) {
      totalCount
      pageInfo { hasNextPage }
      nodes {
        __typename
        ... on IssueFieldSingleSelect {
          id
          fullDatabaseId
          name
          dataType
          options { name }
        }
      }
    }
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
    "issue_node": """
query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) {
    issue(number: $number) {
      id
      number
      updatedAt
      state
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
    "issue_duplicate_of": """
query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) {
    issue(number: $number) {
      number
      duplicateOf { number url }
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
    "issue_node": {
        "variables": {"owner": str, "name": str, "number": int},
        "required": {"owner", "name", "number"},
    },
    "issue_closing_prs": {
        "variables": {"owner": str, "name": str, "number": int},
        "required": {"owner", "name", "number"},
    },
    "pull_request_review_decision": {
        "variables": {"owner": str, "name": str, "number": int},
        "required": {"owner", "name", "number"},
    },
    "issue_duplicate_of": {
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

    def issue_node(self, owner: str, name: str, number: int) -> dict[str, Any]:
        ...

    def issue_closing_prs(self, owner: str, name: str, number: int) -> dict[str, Any]:
        ...

    def pull_request_review_decision(self, owner: str, name: str, number: int) -> str | None:
        ...

    def issue_duplicate_of(self, owner: str, name: str, number: int) -> dict[str, Any] | None:
        ...

    def create_issue(self, owner: str, name: str, payload: dict[str, Any]) -> Any:
        ...

    def update_issue(self, owner: str, name: str, number: int, payload: dict[str, Any]) -> Any:
        ...

    def create_label(self, owner: str, name: str, label: dict[str, Any]) -> Any:
        ...

    def add_labels(self, owner: str, name: str, number: int, labels: list[str]) -> Any:
        ...

    def remove_label(self, owner: str, name: str, number: int, label: str) -> Any:
        ...

    def set_issue_field_values(
        self, owner: str, name: str, number: int, values: list[dict[str, Any]]
    ) -> Any:
        ...

    def add_sub_issue(self, owner: str, name: str, number: int, sub_issue_id: int, replace_parent: bool = False) -> Any:
        ...

    def remove_sub_issue(self, owner: str, name: str, number: int, sub_issue_id: int) -> Any:
        ...

    def add_blocked_by(self, owner: str, name: str, number: int, issue_id: int) -> Any:
        ...

    def remove_blocked_by(self, owner: str, name: str, number: int, issue_id: int) -> Any:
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
    prefix_match = re.search(r"Token:\s+([a-z_]+_)", text)
    if prefix_match:
        prefix = prefix_match.group(1)
        method = {
            "gho_": "oauth",
            "ghp_": "classic_pat",
            "ghs_": "github_app",
            "ghu_": "user_to_server",
            "github_pat_": "fine_grained_pat",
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


WRITE_METHODS = {"POST", "PATCH", "PUT", "DELETE"}
OWNER_REPO_PART_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
CREATE_ISSUE_FIELDS = {
    "title",
    "body",
    "type",
    "status",
    "labels",
    "assignees",
    "issue_field_values",
    "parent_issue_id",
    "duplicate_issue_id",
}
UPDATE_ISSUE_FIELDS = {
    "title",
    "body",
    "state",
    "state_reason",
    "type",
    "status",
    "assignees",
    "duplicate_issue_id",
}
LABEL_FIELDS = {"name", "color", "description"}
FIELD_VALUE_FIELDS = {"field_id", "value"}
ISSUE_STATUSES = {
    "Backlog",
    "Todo",
    "In progress",
    "In review",
    "Done",
    "Not planned",
    "Duplicate",
}
ISSUE_STATES = {"open", "closed"}
STATE_REASONS = {"completed", "not_planned", "duplicate", "reopened"}


def _positive_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _nonempty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _validate_owner_repo(owner: str, name: str) -> None:
    if not _nonempty_string(owner) or not OWNER_REPO_PART_RE.match(owner):
        raise DevflowError(READ_ONLY_VIOLATION, "invalid repository owner", {"owner": owner})
    if not _nonempty_string(name) or not OWNER_REPO_PART_RE.match(name):
        raise DevflowError(READ_ONLY_VIOLATION, "invalid repository name", {"name": name})


def _validate_number(number: Any) -> None:
    if not _positive_int(number):
        raise DevflowError(READ_ONLY_VIOLATION, "issue number must be a positive integer", {"number": number})


def _validate_payload(payload: Any, allowed: set[str]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise DevflowError(READ_ONLY_VIOLATION, "write payload must be an object", {})
    extra = sorted(set(payload) - allowed)
    if extra:
        raise DevflowError(READ_ONLY_VIOLATION, "write payload contains unsupported fields", {"fields": extra})
    return payload


def _validate_string_list(value: Any, field_name: str, max_items: int = 50) -> list[str]:
    if not isinstance(value, list) or not value:
        raise DevflowError(READ_ONLY_VIOLATION, "%s must be a non-empty list" % field_name, {})
    if len(value) > max_items:
        raise DevflowError(READ_ONLY_VIOLATION, "%s has too many items" % field_name, {"max": max_items})
    for item in value:
        if not _nonempty_string(item) or "\n" in item or "\r" in item:
            raise DevflowError(READ_ONLY_VIOLATION, "%s contains an invalid value" % field_name, {})
    return value


def validate_issue_payload(payload: Any, create: bool) -> dict[str, Any]:
    allowed = CREATE_ISSUE_FIELDS if create else UPDATE_ISSUE_FIELDS
    payload = _validate_payload(payload, allowed)
    if create:
        if not _nonempty_string(payload.get("title")):
            raise DevflowError(READ_ONLY_VIOLATION, "create payload requires a title", {})
    for key in ("title", "body", "type", "status", "state", "state_reason"):
        if key in payload and not isinstance(payload[key], str):
            raise DevflowError(READ_ONLY_VIOLATION, "%s must be a string" % key, {})
    if "body" in payload and payload["body"] is None:
        raise DevflowError(READ_ONLY_VIOLATION, "body must be a string", {})
    if "status" in payload and payload["status"] not in ISSUE_STATUSES:
        raise DevflowError(
            READ_ONLY_VIOLATION,
            "status is not a canonical lifecycle value",
            {"status": payload["status"]},
        )
    if "state" in payload and payload["state"] not in ISSUE_STATES:
        raise DevflowError(
            READ_ONLY_VIOLATION,
            "state must be open or closed",
            {"state": payload["state"]},
        )
    if "state_reason" in payload and payload["state_reason"] not in STATE_REASONS:
        raise DevflowError(
            READ_ONLY_VIOLATION,
            "state_reason is not supported",
            {"state_reason": payload["state_reason"]},
        )
    if "type" in payload and not payload["type"].strip():
        raise DevflowError(READ_ONLY_VIOLATION, "type must not be empty", {})
    if "title" in payload and not payload["title"].strip():
        raise DevflowError(READ_ONLY_VIOLATION, "title must not be empty", {})
    if "labels" in payload:
        _validate_string_list(payload["labels"], "labels")
    if "assignees" in payload:
        assignees = _validate_string_list(payload["assignees"], "assignees", max_items=1)
        if len(assignees) != 1:
            raise DevflowError(READ_ONLY_VIOLATION, "exactly one assignee is supported", {})
    if "issue_field_values" in payload:
        values = payload["issue_field_values"]
        if not isinstance(values, list) or not values:
            raise DevflowError(READ_ONLY_VIOLATION, "issue_field_values must be a non-empty list", {})
        for item in values:
            _validate_field_value(item)
    for key in ("parent_issue_id", "duplicate_issue_id"):
        if key in payload and not _positive_int(payload[key]):
            raise DevflowError(READ_ONLY_VIOLATION, "%s must be a positive integer" % key, {})
    if not create and not payload:
        raise DevflowError(READ_ONLY_VIOLATION, "update payload is empty", {})
    return payload


def _validate_field_value(item: Any) -> None:
    if not isinstance(item, dict):
        raise DevflowError(READ_ONLY_VIOLATION, "issue field value must be an object", {})
    extra = sorted(set(item) - FIELD_VALUE_FIELDS)
    if extra:
        raise DevflowError(READ_ONLY_VIOLATION, "issue field value contains unsupported fields", {"fields": extra})
    if not _positive_int(item.get("field_id")):
        raise DevflowError(READ_ONLY_VIOLATION, "issue field value requires a positive field_id", {})
    value = item.get("value")
    if isinstance(value, list):
        if not value or any(not isinstance(entry, (str, int, float)) or isinstance(entry, bool) for entry in value):
            raise DevflowError(READ_ONLY_VIOLATION, "issue field list value is invalid", {})
    elif not isinstance(value, (str, int, float)) or isinstance(value, bool):
        raise DevflowError(READ_ONLY_VIOLATION, "issue field value has an unsupported value type", {})


def validate_label_payload(label: Any) -> dict[str, Any]:
    label = _validate_payload(label, LABEL_FIELDS)
    if not _nonempty_string(label.get("name")):
        raise DevflowError(READ_ONLY_VIOLATION, "label requires a name", {})
    if "color" in label and not _nonempty_string(label["color"]):
        raise DevflowError(READ_ONLY_VIOLATION, "label color must be a string", {})
    if "description" in label and not isinstance(label["description"], str):
        raise DevflowError(READ_ONLY_VIOLATION, "label description must be a string", {})
    return label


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

    def _rest_write(self, method: str, path: str, payload: dict[str, Any] | None = None) -> Any:
        """Execute one explicit, validated write.

        A 2xx response is not treated as confirmation by callers. A timeout,
        lost response, 5xx, or unparseable 2xx response is reported as
        ``RESULT_UNKNOWN`` so the caller reads remote facts before any retry.
        """
        if method not in WRITE_METHODS:
            raise DevflowError(READ_ONLY_VIOLATION, "write method is not allowed", {"method": method})
        if not path.startswith("/repos/"):
            raise DevflowError(READ_ONLY_VIOLATION, "write path is outside the repository scope", {"path": path})
        args = [self.binary, "api", path, "--method", method, "--header", ACCEPT_HEADER]
        body = None
        if payload is not None:
            body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
            args.extend(["--input", "-"])
        try:
            proc = subprocess.run(
                args,
                input=body,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                check=False,
                shell=False,
            )
        except FileNotFoundError as exc:
            raise DevflowError(GH_MISSING, "gh CLI is not installed", {"binary": self.binary}) from exc
        except subprocess.TimeoutExpired as exc:
            raise DevflowError(
                RESULT_UNKNOWN,
                "write request timed out; the remote result is unknown",
                {"method": method, "path": path, "reason": "timeout"},
            ) from exc
        if proc.returncode != 0:
            error = classify_failure(proc.stderr, proc.stdout, proc.returncode)
            status = error.detail.get("status")
            ambiguous = error.code == GH_API_ERROR and (
                status is None or (isinstance(status, int) and 500 <= status <= 599)
            )
            if error.code == TEMPORARILY_UNAVAILABLE or ambiguous:
                raise DevflowError(
                    RESULT_UNKNOWN,
                    "write request failed in a way that may still have applied; the remote result is unknown",
                    {"method": method, "path": path, "status": status, "cause": error.code},
                ) from error
            raise error
        if not proc.stdout.strip():
            return None
        try:
            return json.loads(proc.stdout)
        except json.JSONDecodeError as exc:
            raise DevflowError(
                RESULT_UNKNOWN,
                "write response could not be parsed; the remote result is unknown",
                {"method": method, "path": path},
            ) from exc

    def create_issue(self, owner: str, name: str, payload: dict[str, Any]) -> Any:
        _validate_owner_repo(owner, name)
        validated = validate_issue_payload(payload, create=True)
        return self._rest_write("POST", "/repos/%s/%s/issues" % (owner, name), validated)

    def update_issue(self, owner: str, name: str, number: int, payload: dict[str, Any]) -> Any:
        _validate_owner_repo(owner, name)
        _validate_number(number)
        validated = validate_issue_payload(payload, create=False)
        return self._rest_write(
            "PATCH", "/repos/%s/%s/issues/%d" % (owner, name, number), validated
        )

    def create_label(self, owner: str, name: str, label: dict[str, Any]) -> Any:
        _validate_owner_repo(owner, name)
        validated = validate_label_payload(label)
        return self._rest_write("POST", "/repos/%s/%s/labels" % (owner, name), validated)

    def add_labels(self, owner: str, name: str, number: int, labels: list[str]) -> Any:
        _validate_owner_repo(owner, name)
        _validate_number(number)
        validated = _validate_string_list(labels, "labels")
        return self._rest_write(
            "POST",
            "/repos/%s/%s/issues/%d/labels" % (owner, name, number),
            {"labels": validated},
        )

    def remove_label(self, owner: str, name: str, number: int, label: str) -> Any:
        _validate_owner_repo(owner, name)
        _validate_number(number)
        if not _nonempty_string(label):
            raise DevflowError(READ_ONLY_VIOLATION, "label name is required", {})
        return self._rest_write(
            "DELETE",
            "/repos/%s/%s/issues/%d/labels/%s" % (owner, name, number, quote(label, safe="")),
            None,
        )

    def set_issue_field_values(
        self, owner: str, name: str, number: int, values: list[dict[str, Any]]
    ) -> Any:
        """Add or update only the supplied field values.

        The replace-all PUT variant is deliberately not exposed: it can erase
        unrelated field values if a pre-read is incomplete or stale.
        """
        _validate_owner_repo(owner, name)
        _validate_number(number)
        if not isinstance(values, list) or not values:
            raise DevflowError(READ_ONLY_VIOLATION, "issue_field_values must be a non-empty list", {})
        for item in values:
            _validate_field_value(item)
        return self._rest_write(
            "POST",
            "/repos/%s/%s/issues/%d/issue-field-values" % (owner, name, number),
            {"issue_field_values": values},
        )

    def add_sub_issue(
        self, owner: str, name: str, number: int, sub_issue_id: int, replace_parent: bool = False
    ) -> Any:
        _validate_owner_repo(owner, name)
        _validate_number(number)
        if not _positive_int(sub_issue_id):
            raise DevflowError(READ_ONLY_VIOLATION, "sub_issue_id must be a positive integer", {})
        payload: dict[str, Any] = {"sub_issue_id": sub_issue_id}
        if replace_parent:
            payload["replace_parent"] = True
        return self._rest_write(
            "POST", "/repos/%s/%s/issues/%d/sub_issues" % (owner, name, number), payload
        )

    def remove_sub_issue(self, owner: str, name: str, number: int, sub_issue_id: int) -> Any:
        _validate_owner_repo(owner, name)
        _validate_number(number)
        if not _positive_int(sub_issue_id):
            raise DevflowError(READ_ONLY_VIOLATION, "sub_issue_id must be a positive integer", {})
        return self._rest_write(
            "DELETE",
            "/repos/%s/%s/issues/%d/sub_issue" % (owner, name, number),
            {"sub_issue_id": sub_issue_id},
        )

    def add_blocked_by(self, owner: str, name: str, number: int, issue_id: int) -> Any:
        _validate_owner_repo(owner, name)
        _validate_number(number)
        if not _positive_int(issue_id):
            raise DevflowError(READ_ONLY_VIOLATION, "issue_id must be a positive integer", {})
        return self._rest_write(
            "POST",
            "/repos/%s/%s/issues/%d/dependencies/blocked_by" % (owner, name, number),
            {"issue_id": issue_id},
        )

    def remove_blocked_by(self, owner: str, name: str, number: int, issue_id: int) -> Any:
        _validate_owner_repo(owner, name)
        _validate_number(number)
        if not _positive_int(issue_id):
            raise DevflowError(READ_ONLY_VIOLATION, "issue_id must be a positive integer", {})
        return self._rest_write(
            "DELETE",
            "/repos/%s/%s/issues/%d/dependencies/blocked_by/%d" % (owner, name, number, issue_id),
            None,
        )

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

    def issue_node(self, owner: str, name: str, number: int) -> dict[str, Any]:
        return self._graphql_operation("issue_node", {"owner": owner, "name": name, "number": number})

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

    def issue_duplicate_of(self, owner: str, name: str, number: int) -> dict[str, Any] | None:
        data = self._graphql_operation(
            "issue_duplicate_of", {"owner": owner, "name": name, "number": number}
        )
        issue = (data.get("repository") or {}).get("issue") or {}
        duplicate = issue.get("duplicateOf")
        if duplicate is None:
            return None
        if not isinstance(duplicate, dict):
            raise DevflowError(PARSE_ERROR, "duplicateOf payload is malformed", {})
        return duplicate

    def auth_evidence(self) -> AuthEvidence:
        proc = self._run([self.binary, "auth", "status"])
        if proc.returncode != 0:
            low = (proc.stderr + proc.stdout).lower()
            if "not logged" in low or "no oauth token" in low:
                raise DevflowError(AUTH_MISSING, "gh is not authenticated", {})
            raise classify_failure(proc.stderr, proc.stdout, proc.returncode)
        return parse_auth_status(proc.stdout + "\n" + proc.stderr)
