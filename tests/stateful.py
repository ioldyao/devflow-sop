"""Stateful no-network GitHub fake for Slice B write tests."""

from __future__ import annotations

from typing import Any

from devflow.errors import NOT_FOUND, RESULT_UNKNOWN, DevflowError
from devflow.identity import IdentityResult
from devflow.transport import AuthEvidence, Paginated
from tests.support import make_identity


STATUS_CATEGORIES = {
    "Backlog": "backlog",
    "Todo": "planned",
    "In progress": "started",
    "In review": "started",
    "Done": "completed",
    "Not planned": "not_planned",
    "Duplicate": "duplicate",
}

LIFECYCLE_LABEL_NAMES = [
    "devflow:status/backlog",
    "devflow:status/todo",
    "devflow:status/in-progress",
    "devflow:status/in-review",
    "devflow:status/done",
    "devflow:status/not-planned",
    "devflow:status/duplicate",
]
RISK_LABEL_NAMES = [
    "devflow:risk/lightweight",
    "devflow:risk/standard",
    "devflow:risk/high",
]

BODY = "## Problem\nUsers cannot resume.\n\n## Current snapshot\n- Status: Backlog\n\n## Decision log\n- Keep history."


class StatefulTransport:
    def __init__(self, permissions: dict[str, Any] | None = None):
        self.repository = {
            "id": "R_test",
            "node_id": "R_test",
            "database_id": 1494288900,
            "full_name": "owner/repo",
            "default_branch": "main",
            "visibility": "public",
            "has_issues": True,
            "permissions": permissions if permissions is not None else {"push": True, "triage": True},
        }
        self.actor = "octocat"
        self.auth = AuthEvidence(method="oauth", actor=self.actor, scopes=["repo"])
        self.issue_ids = {42: 4200, 30: 3000, 31: 3100, 55: 5500, 56: 5600, 57: 5700}
        self.issues: dict[int, dict[str, Any]] = {
            42: self._issue(42, "Implement native status query", "open", "Backlog"),
            30: self._issue(30, "Blocker", "open", "Backlog"),
            31: self._issue(31, "Second blocker", "open", "Backlog"),
            55: self._issue(55, "Child one", "open", "Todo"),
            56: self._issue(56, "Child two", "open", "Todo"),
            57: self._issue(57, "Original issue", "open", "Todo"),
        }
        self.issue = self.issues[42]
        self.statuses = [{"id": index + 1, "name": name, "category": category} for index, (name, category) in enumerate(STATUS_CATEGORIES.items())]
        self.types = [
            {"id": 1, "name": "Task", "is_enabled": True},
            {"id": 2, "name": "Bug", "is_enabled": True},
            {"id": 3, "name": "Feature", "is_enabled": True},
        ]
        self.field_defs = {
            "repository": {
                "issueFields": {
                    "totalCount": 2,
                    "pageInfo": {"hasNextPage": False},
                    "nodes": [
                        {
                            "__typename": "IssueFieldSingleSelect",
                            "id": "IF_risk",
                            "fullDatabaseId": "11",
                            "name": "Risk",
                            "dataType": "single_select",
                            "options": [
                                {"name": "Lightweight"},
                                {"name": "Standard"},
                                {"name": "High-risk"},
                            ],
                        },
                        {
                            "__typename": "IssueFieldText",
                            "id": "IF_note",
                            "fullDatabaseId": "12",
                            "name": "Note",
                            "dataType": "text",
                        },
                    ],
                }
            }
        }
        self.labels = ["devflow:kind/feature"]
        self.field_values = [
            {
                "issue_field_id": 12,
                "issue_field_name": "Note",
                "data_type": "text",
                "value": "keep me",
            }
        ]
        self.field_values_get = None
        self.field_values_list = None
        self.field_values_complete = True
        self.blocked_by: list[dict[str, Any]] = []
        self.sub_issues: list[dict[str, Any]] = []
        self.repo_labels = [{"name": "devflow:kind/feature", "color": "ededed", "description": None}]
        self.search_items: list[dict[str, Any]] = []
        self.search_response: dict[str, Any] | None = None
        self.calls: list[tuple[Any, ...]] = []
        self.write_calls: list[tuple[str, str, Any]] = []
        self.fail_writes: dict[tuple[str, str], DevflowError] = {}
        self.lose_writes: set[tuple[str, str]] = set()
        self.silent_drop: set[str] = set()
        self._clock = 0

    def identity(self) -> IdentityResult:
        return make_identity(repository=self.repository)

    def _tick(self) -> str:
        self._clock += 1
        return "2026-12-13T00:00:%02dZ" % self._clock

    def _issue(self, number: int, title: str, state: str, status: str) -> dict[str, Any]:
        return {
            "id": self.issue_ids.get(number, number * 1000) if hasattr(self, "issue_ids") else number * 1000,
            "number": number,
            "title": title,
            "body": BODY,
            "state": state,
            "state_reason": None,
            "updated_at": "2026-12-13T00:00:00Z",
            "html_url": "https://github.com/owner/repo/issues/%d" % number,
            "repository_url": "https://api.github.com/repos/owner/repo",
            "status": {"name": status, "category": STATUS_CATEGORIES[status]},
            "issue_type": {"name": "Feature"},
            "labels": [{"name": "devflow:kind/feature"}],
            "assignees": [],
            "milestone": None,
        }

    # ---- reads -----------------------------------------------------------
    def rest_get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        self.calls.append(("rest_get", path, params))
        if path in {"/repos/owner/repo", "/repositories/R_test"}:
            return self.repository
        if path == "/repos/owner/repo/planning-statuses":
            return self.statuses
        if path == "/repos/owner/repo/issue-types":
            return self.types
        if path == "/search/issues":
            if self.search_response is not None:
                return self.search_response
            return {"items": self.search_items, "total_count": len(self.search_items), "incomplete_results": False}
        if path.endswith("/issue-field-values"):
            if self.field_values_get is not None:
                return list(self.field_values_get)
            return list(self.field_values)
        if path.startswith("/repos/owner/repo/issues/"):
            number = int(path.rsplit("/", 1)[-1])
            if number in self.issues:
                return self.issues[number]
        raise DevflowError(NOT_FOUND, "fixture route not found", {"path": path})

    def rest_list(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        max_pages: int = 10,
        per_page: int = 100,
    ) -> Paginated:
        self.calls.append(("rest_list", path, params))
        if path == "/repos/owner/repo/labels":
            return Paginated(list(self.repo_labels), 1, True, False)
        if path.endswith("/issue-field-values"):
            values = self.field_values_list if self.field_values_list is not None else self.field_values
            return Paginated(list(values), 1, self.field_values_complete, not self.field_values_complete)
        if path == "/repos/owner/repo/issues/42/labels":
            return Paginated([{"name": name} for name in self.labels], 1, True, False)
        if path.startswith("/repos/owner/repo/issues/") and path.endswith("/labels"):
            number = int(path.split("/")[-2])
            issue = self.issues.get(number)
            if issue is None:
                raise DevflowError(NOT_FOUND, "fixture route not found", {"path": path})
            return Paginated(list(issue.get("labels") or []), 1, True, False)
        if path == "/repos/owner/repo/issues/42/dependencies/blocked_by":
            return Paginated(list(self.blocked_by), 1, True, False)
        if path == "/repos/owner/repo/issues/42/sub_issues":
            return Paginated(list(self.sub_issues), 1, True, False)
        if path.endswith("/sub_issues"):
            number = int(path.split("/")[-2])
            target = self.issues.get(number)
            if target is None:
                raise DevflowError(NOT_FOUND, "fixture route not found", {"path": path})
            parent = target.get("parent_number")
            items = self.sub_issues if parent == 42 else []
            return Paginated(list(items), 1, True, False)
        if path == "/repos/owner/repo/issues/42/timeline":
            return Paginated([], 1, True, False)
        raise DevflowError(NOT_FOUND, "fixture route not found", {"path": path})

    def issue_fields(self, owner: str, name: str) -> dict[str, Any]:
        self.calls.append(("issue_fields", owner, name))
        return self.field_defs

    def projects(self, owner: str, name: str) -> dict[str, Any]:
        raise DevflowError(NOT_FOUND, "not used", {})

    def repository_node(self, node_id: str) -> dict[str, Any]:
        if node_id != "R_test":
            raise DevflowError(NOT_FOUND, "unknown repository node", {"id": node_id})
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

    def issue_closing_prs(self, owner: str, name: str, number: int) -> dict[str, Any]:
        return {"nodes": [], "total_count": 0, "complete": True, "truncated": False}

    def pull_request_review_decision(self, owner: str, name: str, number: int) -> str | None:
        return None

    def issue_duplicate_of(self, owner: str, name: str, number: int) -> dict[str, Any] | None:
        issue = self.issues.get(number) or {}
        return issue.get("duplicate_of")

    def auth_evidence(self) -> AuthEvidence:
        self.calls.append(("auth_evidence",))
        return self.auth

    # ---- writes ----------------------------------------------------------
    def _before_write(self, method: str, path: str) -> bool:
        key = (method, path)
        self.write_calls.append((method, path, None))
        if key in self.fail_writes:
            raise self.fail_writes[key]
        return key in self.lose_writes

    def _after_write(self, lose: bool) -> None:
        if lose:
            raise DevflowError(RESULT_UNKNOWN, "lost response after applying the write", {})

    def _apply_issue_payload(self, issue: dict[str, Any], payload: dict[str, Any]) -> None:
        for key in ("title", "body", "state", "state_reason"):
            if key in payload:
                issue[key] = payload[key]
        if "status" in payload:
            status = payload["status"]
            issue["status"] = {"name": status, "category": STATUS_CATEGORIES[status]}
            if status in {"Done", "Not planned", "Duplicate"}:
                issue["state"] = "closed"
            elif issue["state"] == "closed":
                issue["state"] = "open"
            if status == "Done":
                issue["state_reason"] = "completed"
            elif status == "Not planned":
                issue["state_reason"] = "not_planned"
            elif status == "Duplicate":
                issue["state_reason"] = "duplicate"
                duplicate_id = payload.get("duplicate_issue_id")
                duplicate = next(
                    (num for num, identifier in self.issue_ids.items() if identifier == duplicate_id),
                    None,
                )
                if duplicate is not None:
                    issue["duplicate_of"] = {
                        "number": duplicate,
                        "url": "https://github.com/owner/repo/issues/%d" % duplicate,
                    }
        if "type" in payload and "type" not in self.silent_drop:
            issue["issue_type"] = {"name": payload["type"]}
        if "assignees" in payload and "assignees" not in self.silent_drop:
            issue["assignees"] = [{"login": login} for login in payload["assignees"]]
        issue["updated_at"] = self._tick()

    def create_issue(self, owner: str, name: str, payload: dict[str, Any]) -> Any:
        path = "/repos/%s/%s/issues" % (owner, name)
        lose = self._before_write("POST", path)
        number = max(self.issues) + 1
        issue = self._issue(number, payload["title"], "open", "Backlog")
        issue["body"] = payload.get("body", "")
        issue["labels"] = []
        issue["issue_type"] = None
        if "status" in payload:
            issue["status"] = {"name": payload["status"], "category": STATUS_CATEGORIES[payload["status"]]}
        if "type" in payload and "type" not in self.silent_drop:
            issue["issue_type"] = {"name": payload["type"]}
        if "labels" in payload and "labels" not in self.silent_drop:
            issue["labels"] = [{"name": label} for label in payload["labels"]]
        if "assignees" in payload and "assignees" not in self.silent_drop:
            issue["assignees"] = [{"login": login} for login in payload["assignees"]]
        if "issue_field_values" in payload:
            self.field_values = [
                {
                    "issue_field_id": item["field_id"],
                    "issue_field_name": "Risk" if item["field_id"] == 11 else "Field",
                    "data_type": "single_select" if item["field_id"] == 11 else "text",
                    "value": item["value"],
                }
                for item in payload["issue_field_values"]
            ]
        if "parent_issue_id" in payload:
            parent = next((num for num, identifier in self.issue_ids.items() if identifier == payload["parent_issue_id"]), None)
            if parent:
                self.issues[parent]["parent_number"] = parent
                self.sub_issues.append(
                {
                    "number": number,
                    "id": issue["id"],
                    "state": "open",
                    "repository_url": "https://api.github.com/repos/owner/repo",
                }
            )
        self.issues[number] = issue
        self.search_items = [
            {
                "number": number,
                "title": issue["title"],
                "body": issue.get("body", ""),
                "state": "open",
                "html_url": issue["html_url"],
                "repository_url": "https://api.github.com/repos/owner/repo",
                "created_at": "2099-01-01T00:00:00Z",
                "user": {"login": self.actor},
            }
        ]
        self._after_write(lose)
        return dict(issue)

    def update_issue(self, owner: str, name: str, number: int, payload: dict[str, Any]) -> Any:
        path = "/repos/%s/%s/issues/%d" % (owner, name, number)
        lose = self._before_write("PATCH", path)
        issue = self.issues[number]
        self._apply_issue_payload(issue, payload)
        self._after_write(lose)
        return dict(issue)

    def create_label(self, owner: str, name: str, label: dict[str, Any]) -> Any:
        path = "/repos/%s/%s/labels" % (owner, name)
        lose = self._before_write("POST", path)
        self.repo_labels.append(dict(label))
        self._after_write(lose)
        return dict(label)

    def add_labels(self, owner: str, name: str, number: int, labels: list[str]) -> Any:
        path = "/repos/%s/%s/issues/%d/labels" % (owner, name, number)
        lose = self._before_write("POST", path)
        for label in labels:
            if label not in self.labels:
                self.labels.append(label)
        self._after_write(lose)
        return [{"name": label} for label in self.labels]

    def remove_label(self, owner: str, name: str, number: int, label: str) -> Any:
        path = "/repos/%s/%s/issues/%d/labels/%s" % (owner, name, number, label)
        lose = self._before_write("DELETE", path)
        self.labels = [value for value in self.labels if value != label]
        self._after_write(lose)
        return [{"name": value} for value in self.labels]

    def set_issue_field_values(
        self, owner: str, name: str, number: int, values: list[dict[str, Any]], replace: bool = False
    ) -> Any:
        method = "PUT" if replace else "POST"
        path = "/repos/%s/%s/issues/%d/issue-field-values" % (owner, name, number)
        lose = self._before_write(method, path)
        if replace:
            self.field_values = [
                {"issue_field_id": item["field_id"], "value": item["value"]} for item in values
            ]
        else:
            by_id = {item["issue_field_id"]: item for item in self.field_values}
            for item in values:
                by_id[item["field_id"]] = {
                    "issue_field_id": item["field_id"],
                    "issue_field_name": by_id.get(item["field_id"], {}).get("issue_field_name"),
                    "data_type": by_id.get(item["field_id"], {}).get("data_type", "single_select"),
                    "value": item["value"],
                }
            self.field_values = list(by_id.values())
        self.field_values_list = None
        self.field_values_get = None
        self._after_write(lose)
        return list(self.field_values)

    def add_sub_issue(self, owner: str, name: str, number: int, sub_issue_id: int, replace_parent: bool = False) -> Any:
        path = "/repos/%s/%s/issues/%d/sub_issues" % (owner, name, number)
        lose = self._before_write("POST", path)
        child = next((num for num, identifier in self.issue_ids.items() if identifier == sub_issue_id), None)
        if child and all(item["id"] != sub_issue_id for item in self.sub_issues):
            self.sub_issues.append(
                {
                    "number": child,
                    "id": sub_issue_id,
                    "state": "open",
                    "repository_url": "https://api.github.com/repos/owner/repo",
                }
            )
        self._after_write(lose)
        return {"sub_issues": list(self.sub_issues)}

    def remove_sub_issue(self, owner: str, name: str, number: int, sub_issue_id: int) -> Any:
        path = "/repos/%s/%s/issues/%d/sub_issue" % (owner, name, number)
        lose = self._before_write("DELETE", path)
        self.sub_issues = [item for item in self.sub_issues if item["id"] != sub_issue_id]
        self._after_write(lose)
        return {"sub_issues": list(self.sub_issues)}

    def add_blocked_by(self, owner: str, name: str, number: int, issue_id: int) -> Any:
        path = "/repos/%s/%s/issues/%d/dependencies/blocked_by" % (owner, name, number)
        lose = self._before_write("POST", path)
        blocker = next((num for num, identifier in self.issue_ids.items() if identifier == issue_id), None)
        if blocker and all(item["id"] != issue_id for item in self.blocked_by):
            self.blocked_by.append(
                {
                    "number": blocker,
                    "id": issue_id,
                    "state": "open",
                    "repository_url": "https://api.github.com/repos/owner/repo",
                }
            )
        self._after_write(lose)
        return {"blocked_by": list(self.blocked_by)}

    def remove_blocked_by(self, owner: str, name: str, number: int, issue_id: int) -> Any:
        path = "/repos/%s/%s/issues/%d/dependencies/blocked_by/%d" % (owner, name, number, issue_id)
        lose = self._before_write("DELETE", path)
        self.blocked_by = [item for item in self.blocked_by if item["id"] != issue_id]
        self._after_write(lose)
        return {"blocked_by": list(self.blocked_by)}
