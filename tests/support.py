"""Test support: local fixtures and a no-network transport."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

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
    )


class MockTransport:
    def __init__(
        self,
        routes: dict[str, Any] | None = None,
        graphql_routes: dict[str, Any] | None = None,
        list_routes: dict[str, Any] | None = None,
        auth: AuthEvidence | None = None,
    ):
        self.routes = routes or {}
        self.graphql_routes = graphql_routes or {}
        self.list_routes = list_routes or {}
        self.auth = auth or AuthEvidence(method="oauth", actor="octocat", scopes=["repo"])
        self.calls: list[tuple[Any, ...]] = []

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

    def graphql(self, query: str, variables: dict[str, Any] | None = None) -> dict[str, Any]:
        self.calls.append(("graphql", query, variables))
        for marker, value in self.graphql_routes.items():
            if marker in query:
                if isinstance(value, DevflowError):
                    raise value
                if callable(value):
                    return value(variables)
                return value
        raise DevflowError(NOT_FOUND, "GraphQL fixture route not found", {})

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

    def auth_evidence(self) -> AuthEvidence:
        self.calls.append(("auth_evidence",))
        return self.auth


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
        "/repos/owner/repo/pulls/8/reviews": load_fixture("github/reviews.json"),
        "/repos/owner/repo/planning-statuses": load_fixture("github/planning_statuses.json"),
        "/repos/owner/repo/issue-types": load_fixture("github/issue_types.json"),
        "/repos/owner/repo/labels": [{"name": "devflow:kind/feature"}],
        "/search/issues": load_fixture("github/search_issues.json"),
    }


def standard_graphql_routes() -> dict[str, Any]:
    return {
        "issueFields": {"repository": {"issueFields": {"totalCount": 1}}},
        "projectsV2": {"repository": {"projectsV2": {"totalCount": 0}}},
    }


def standard_transport() -> MockTransport:
    return MockTransport(
        routes=standard_routes(),
        graphql_routes=standard_graphql_routes(),
        list_routes={"/repos/owner/repo/issues/42/timeline": Paginated(load_fixture("github/timeline.json"), 1, True, False)},
    )
