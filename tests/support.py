"""Test support: local fixtures and a no-network transport."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from devflow.config import ConfigResult, validate_config
from devflow.errors import NOT_FOUND, DevflowError
from devflow.identity import GitRemote, IdentityResult, Target
from devflow.transport import AuthEvidence, Paginated

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(relative: str) -> Any:
    with (FIXTURES / relative).open(encoding="utf-8") as handle:
        return json.load(handle)


def fixture_text(relative: str) -> str:
    return (FIXTURES / relative).read_text(encoding="utf-8")


def valid_config() -> ConfigResult:
    result = validate_config(load_fixture("config/valid.json"))
    result.path = "tests/fixtures/config/valid.json"
    return result


def make_identity(repository: dict[str, Any] | None = None, remotes: list[GitRemote] | None = None) -> IdentityResult:
    repo = repository or load_fixture("github/repository.json")
    repository_view = {
        "id": repo.get("node_id") or repo.get("id"),
        "node_id": repo.get("node_id"),
        "database_id": repo.get("id"),
        "full_name": repo.get("full_name"),
        "default_branch": repo.get("default_branch"),
        "visibility": repo.get("visibility"),
        "has_issues": repo.get("has_issues", True),
        "permissions": repo.get("permissions"),
    }
    remote_list = remotes if remotes is not None else [
        GitRemote(
            name="origin",
            url="git@github.com:owner/repo.git",
            host="github.com",
            owner="owner",
            repo="repo",
            is_origin=True,
        )
    ]
    return IdentityResult(
        repo_root=".",
        target=Target(full_name=repository_view["full_name"], repository_id=repository_view["id"], source="config"),
        repository=repository_view,
        remotes=remote_list,
        origin=next((remote for remote in remote_list if remote.is_origin), None),
        upstream=next((remote for remote in remote_list if remote.is_upstream), None),
        fork=False,
        warnings=[],
        policy_match=True,
    )


class MockTransport:
    def __init__(
        self,
        routes: dict[str, Any] | None = None,
        graphql_routes: dict[str, Any] | None = None,
        list_routes: dict[str, Any] | None = None,
        auth: AuthEvidence | None = None,
        write_routes: dict[tuple[str, str], Any] | None = None,
    ):
        self.routes = routes or {}
        self.graphql_routes = graphql_routes or {}
        self.list_routes = list_routes or {}
        self.write_routes = write_routes or {}
        self.auth = auth or AuthEvidence(method="oauth", actor="octocat", scopes=["repo"])
        self.calls: list[tuple[Any, ...]] = []
        self.write_calls: list[tuple[str, str, Any]] = []

    def rest_get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        self.calls.append(("rest_get", path, params))
        value = self.routes.get(path)
        if value is None:
            raise DevflowError(NOT_FOUND, "fixture route not found", {"path": path})
        if isinstance(value, DevflowError):
            raise value
        if callable(value):
            return value(params)
        return value

    def rest_list(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        max_pages: int = 10,
        per_page: int = 100,
    ) -> Paginated:
        self.calls.append(("rest_list", path, params))
        value = self.list_routes.get(path)
        if value is not None:
            if isinstance(value, DevflowError):
                raise value
            return value
        data = self.rest_get(path, params)
        if isinstance(data, list):
            return Paginated(items=data, pages=1, complete=True, truncated=False)
        raise DevflowError(NOT_FOUND, "list fixture route not found", {"path": path})

    def _graphql_value(self, keys: tuple[str, ...], variables: dict[str, Any]) -> Any:
        for key in keys:
            if key in self.graphql_routes:
                value = self.graphql_routes[key]
                if isinstance(value, DevflowError):
                    raise value
                if callable(value):
                    return value(variables)
                return value
        raise DevflowError(NOT_FOUND, "GraphQL fixture route not found", {"keys": keys})

    def issue_fields(self, owner: str, name: str) -> dict[str, Any]:
        self.calls.append(("issue_fields", owner, name))
        value = self._graphql_value(("issue_fields", "issueFields"), {"owner": owner, "name": name})
        return value

    def projects(self, owner: str, name: str) -> dict[str, Any]:
        self.calls.append(("projects", owner, name))
        value = self._graphql_value(("projects", "projectsV2"), {"owner": owner, "name": name})
        return value

    def repository_node(self, node_id: str) -> dict[str, Any]:
        self.calls.append(("repository_node", node_id))
        value = self._graphql_value(("repository_node", "node("), {"id": node_id})
        return value

    def issue_node(self, owner: str, name: str, number: int) -> dict[str, Any]:
        self.calls.append(("issue_node", owner, name, number))
        value = self._graphql_value(
            ("issue_node", "issue("),
            {"owner": owner, "name": name, "number": number},
        )
        return value

    def issue_closing_prs(self, owner: str, name: str, number: int) -> dict[str, Any]:
        self.calls.append(("issue_closing_prs", owner, name, number))
        value = self._graphql_value(
            ("issue_closing_prs", "closedByPullRequestsReferences"),
            {"owner": owner, "name": name, "number": number},
        )
        if isinstance(value, list):
            return {"nodes": value, "total_count": len(value), "complete": True, "truncated": False}
        if isinstance(value, dict):
            if "nodes" in value:
                nodes = value.get("nodes") or []
                complete = bool(value.get("complete", True)) and not bool(value.get("truncated", False))
                return {
                    "nodes": nodes,
                    "total_count": value.get("total_count", len(nodes)),
                    "complete": complete,
                    "truncated": not complete,
                }
            issue = (value.get("repository") or {}).get("issue") or {}
            connection = issue.get("closedByPullRequestsReferences") or {}
            nodes = connection.get("nodes") or []
            has_next = bool((connection.get("pageInfo") or {}).get("hasNextPage"))
            total = connection.get("totalCount")
            complete = not has_next and (not isinstance(total, int) or len(nodes) >= total)
            return {
                "nodes": nodes,
                "total_count": total if isinstance(total, int) else None,
                "complete": complete,
                "truncated": not complete,
            }
        raise DevflowError(NOT_FOUND, "issue_closing_prs fixture shape invalid", {})

    def pull_request_review_decision(self, owner: str, name: str, number: int) -> str | None:
        self.calls.append(("pull_request_review_decision", owner, name, number))
        value = self._graphql_value(
            ("pull_request_review_decision", "reviewDecision"),
            {"owner": owner, "name": name, "number": number},
        )
        if value is None or isinstance(value, str):
            return value
        if isinstance(value, dict):
            if "reviewDecision" in value:
                return value["reviewDecision"]
            pull = (value.get("repository") or {}).get("pullRequest") or {}
            return pull.get("reviewDecision")
        raise DevflowError(NOT_FOUND, "review decision fixture shape invalid", {})

    def _write(self, method: str, path: str, payload: Any = None) -> Any:
        self.calls.append(("write", method, path, payload))
        self.write_calls.append((method, path, payload))
        value = self.write_routes.get((method, path))
        if value is None:
            raise DevflowError(NOT_FOUND, "write fixture route not found", {"method": method, "path": path})
        if isinstance(value, DevflowError):
            raise value
        if callable(value):
            return value(payload)
        return value

    def create_issue(self, owner: str, name: str, payload: dict[str, Any]) -> Any:
        return self._write("POST", "/repos/%s/%s/issues" % (owner, name), payload)

    def update_issue(self, owner: str, name: str, number: int, payload: dict[str, Any]) -> Any:
        return self._write("PATCH", "/repos/%s/%s/issues/%d" % (owner, name, number), payload)

    def create_label(self, owner: str, name: str, label: dict[str, Any]) -> Any:
        return self._write("POST", "/repos/%s/%s/labels" % (owner, name), label)

    def add_labels(self, owner: str, name: str, number: int, labels: list[str]) -> Any:
        return self._write(
            "POST", "/repos/%s/%s/issues/%d/labels" % (owner, name, number), {"labels": labels}
        )

    def remove_label(self, owner: str, name: str, number: int, label: str) -> Any:
        return self._write(
            "DELETE", "/repos/%s/%s/issues/%d/labels/%s" % (owner, name, number, label), None
        )

    def set_issue_field_values(
        self, owner: str, name: str, number: int, values: list[dict[str, Any]], replace: bool = False
    ) -> Any:
        method = "PUT" if replace else "POST"
        return self._write(
            method,
            "/repos/%s/%s/issues/%d/issue-field-values" % (owner, name, number),
            {"issue_field_values": values},
        )

    def add_sub_issue(
        self, owner: str, name: str, number: int, sub_issue_id: int, replace_parent: bool = False
    ) -> Any:
        payload = {"sub_issue_id": sub_issue_id}
        if replace_parent:
            payload["replace_parent"] = True
        return self._write(
            "POST", "/repos/%s/%s/issues/%d/sub_issues" % (owner, name, number), payload
        )

    def remove_sub_issue(self, owner: str, name: str, number: int, sub_issue_id: int) -> Any:
        return self._write(
            "DELETE",
            "/repos/%s/%s/issues/%d/sub_issue" % (owner, name, number),
            {"sub_issue_id": sub_issue_id},
        )

    def add_blocked_by(self, owner: str, name: str, number: int, issue_id: int) -> Any:
        return self._write(
            "POST",
            "/repos/%s/%s/issues/%d/dependencies/blocked_by" % (owner, name, number),
            {"issue_id": issue_id},
        )

    def remove_blocked_by(self, owner: str, name: str, number: int, issue_id: int) -> Any:
        return self._write(
            "DELETE",
            "/repos/%s/%s/issues/%d/dependencies/blocked_by/%d" % (owner, name, number, issue_id),
            None,
        )

    def issue_duplicate_of(self, owner: str, name: str, number: int) -> dict[str, Any] | None:
        self.calls.append(("issue_duplicate_of", owner, name, number))
        value = self._graphql_value(
            ("issue_duplicate_of", "duplicateOf"),
            {"owner": owner, "name": name, "number": number},
        )
        if value is None or isinstance(value, dict):
            return value
        raise DevflowError(NOT_FOUND, "duplicateOf fixture shape invalid", {})

    def auth_evidence(self) -> AuthEvidence:
        self.calls.append(("auth_evidence",))
        return self.auth


def repository_node_fixture() -> dict[str, Any]:
    return {
        "node": {
            "id": "R_test",
            "databaseId": 1494288900,
            "nameWithOwner": "owner/repo",
            "visibility": "public",
            "hasIssuesEnabled": True,
            "defaultBranchRef": {"name": "main"},
        }
    }


def standard_routes(issue: dict[str, Any] | None = None) -> dict[str, Any]:
    issue = issue or load_fixture("github/issue.json")
    return {
        "/repos/owner/repo/issues/42": issue,
        "/repos/owner/repo/issues/42/issue-field-values": load_fixture("github/issue_field_values.json"),
        "/repos/owner/repo/issues/42/sub_issues": load_fixture("github/sub_issues.json"),
        "/repos/owner/repo/issues/42/dependencies/blocked_by": load_fixture("github/blocked_by.json"),
        "/repos/owner/repo/issues/42/dependencies/blocking": load_fixture("github/blocking.json"),
        "/repos/owner/repo/pulls/8": load_fixture("github/pull.json"),
        "/repos/owner/repo/commits/abc123/check-runs": load_fixture("github/check_runs.json"),
        "/repos/owner/repo/commits/abc123/status": load_fixture("github/commit_status.json"),
        "/repos/owner/repo/pulls/8/reviews": load_fixture("github/reviews.json"),
        "/repos/owner/repo/planning-statuses": load_fixture("github/planning_statuses.json"),
        "/repos/owner/repo/issue-types": load_fixture("github/issue_types.json"),
        "/repos/owner/repo/labels": [{"name": "devflow:kind/feature"}],
        "/repos/owner/repo/issues": load_fixture("github/open_issues.json"),
        "/repos/owner/repo/pulls": load_fixture("github/open_pulls.json"),
        "/search/issues": load_fixture("github/search_issues.json"),
    }


def standard_graphql_routes() -> dict[str, Any]:
    return {
        "issue_fields": {"repository": {"issueFields": {"totalCount": 1}}},
        "projects": {"repository": {"projectsV2": {"totalCount": 0}}},
        "repository_node": repository_node_fixture(),
        "issue_closing_prs": [],
        "pull_request_review_decision": None,
    }


def standard_transport() -> MockTransport:
    return MockTransport(
        routes=standard_routes(),
        graphql_routes=standard_graphql_routes(),
        list_routes={"/repos/owner/repo/issues/42/timeline": Paginated(load_fixture("github/timeline.json"), 1, True, False)},
    )


def confirmed_transport() -> MockTransport:
    transport = standard_transport()
    transport.graphql_routes["issue_closing_prs"] = [
        {
            "number": 8,
            "url": "https://github.com/owner/repo/pull/8",
            "repository": {"nameWithOwner": "owner/repo"},
        }
    ]
    return transport
