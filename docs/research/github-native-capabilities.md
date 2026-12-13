# GitHub native capabilities — v0.2 research

Status: research note for the v0.2 design. Not an implementation contract. No implementation is authorized.

Research date: 2026-12-13. Repository: `ioldyao/devflow-sop` (personal account). CLI: `gh 2.46.0`. GitHub REST API version referenced by current docs: `2026-03-10`.

This note replaces the earlier assumption that a custom JSON snapshot must be the authoritative task state. GitHub now exposes native issue status, issue types, issue fields, repository boards, and optional Projects status synchronization. The design should use those first and add only the metadata GitHub does not model.

## Method

- Read current GitHub Docs and changelogs for issue statuses, repository boards, issue types, issue fields, Projects, sub-issues, dependencies, milestones, pull requests, Actions, and rulesets.
- Probed the live API and CLI against this public repository, read-only.
- Did not write to any issue, project, label, field, branch, or repository.
- Did not refresh or broaden the current token's scopes.

## Live capability probe (this account and repository)

| Probe | Result |
|---|---|
| `GET /repos/ioldyao/devflow-sop/planning-statuses` | 200; seven statuses returned (`Backlog`, `Todo`, `In progress`, `In review`, `Done`, `Not planned`, `Duplicate`) |
| GraphQL `repository.planningStatuses` | 7 statuses with categories and open/closed state |
| GraphQL `repository.issueTypes` | 3 types: `Task`, `Bug`, `Feature` |
| `GET /repos/ioldyao/devflow-sop/issues/1` | includes `status: { name: "Backlog", category: "backlog" }` |
| `GET /repos/ioldyao/devflow-sop/issues/1/issue-field-values` | `[]` (no field values) |
| GraphQL `repository.issueFields` | `totalCount: 0` |
| GraphQL `viewer.issueFields` / `viewer.issueTypes` | `FORBIDDEN` |
| REST `GET /user/issue-fields` / `GET /user/issue-types` | 403; requires `read:user` scope |
| GraphQL `repository.projectsV2` | insufficient scopes; requires `read:project` |
| `GET /repos/ioldyao/devflow-sop/issues/1/sub_issues` | `[]`; endpoint exists |
| `GET /repos/ioldyao/devflow-sop/issues/1/dependencies/blocked_by` | `[]`; endpoint exists |
| `gh issue create --help`, `gh issue edit --help` | no status/type/field flags in 2.46.0 |
| GraphQL `UpdateIssueInput` | includes `statusId`, `issueTypeId`, `issueFieldUpdates` |
| GraphQL `CreateIssueInput` | includes `statusId`, `issueTypeId`, `parentIssueId`, `projectV2Ids`, `issueFields` |
| GraphQL `createProjectV2View` | supports `BOARD_LAYOUT` |
| GraphQL mutations for `ProjectV2Workflow` | only `deleteProjectV2Workflow`; no update/enable mutation found |
| REST issue update docs | no `If-Match`, no `412`, no documented ETag/lost-update prevention |

## Issue status

Issue status is a native lifecycle state on the issue, not only a project field.

Seven fixed statuses:

| Status | Category key | Issue state |
|---|---|---|
| Backlog | `backlog` | Open |
| Todo | `planned` | Open |
| In progress | `started` | Open |
| In review | `started` | Open |
| Done | `completed` | Closed as completed |
| Not planned | `not_planned` | Closed as not planned |
| Duplicate | `duplicate` | Closed as duplicate |

Facts:

- Statuses are fixed; the current documentation does not describe creating custom statuses. A status cannot be removed from an issue.
- New and reopened issues default to `Backlog` unless another status is selected.
- Older issues may be statusless until a person or GitHub assigns a status.
- Selecting a closing-category status closes the issue; selecting an open-category status reopens it. Closing an issue assigns the status matching its close reason.
- Changing from `Done` to `Not planned` requires both close and reopen permission.
- Permissions: triage or higher can choose status. GitHub Apps need Issues write. `GITHUB_TOKEN` workflows need `issues: write`. Archived or locked repositories prevent status selection.
- Search filter: `status:`. The `not_planned` category is written `not-planned` in search.
- API: REST `status` parameter on issue create/update; `GET /repos/{owner}/{repo}/planning-statuses`; GraphQL `Issue.status`, `Repository.planningStatuses`, `setIssueStatus`; MCP server; webhooks/workflows.
- `setIssueStatus` closes or reopens the issue when the category calls for it. `Duplicate` requires `duplicateIssueId`.

### Automatic status transitions

GitHub advances status automatically on issue/PR events. These changes generally move forward and do not close or reopen an issue; the exception is `In review` moving back to `In progress` when the last ready PR leaves review.

| Trigger | From | To |
|---|---|---|
| Draft PR linked or reopened | none, Backlog, Todo | In progress |
| Ready PR linked/reopened, or draft marked ready | none, Backlog, Todo, In progress | In review |
| Last ready linked PR becomes draft, closes unmerged, or is unlinked | In review | In progress |
| Person assigned | none, Backlog | Todo |
| Agent assigned (for example Copilot) | none, Backlog, Todo | In progress |
| Person or agent assigned while a linked PR is ready | none, Backlog, Todo, In progress | In review |

Only PRs in the same repository, or in a public repository, affect issue status. Actors without status permission cannot cause an automatic change.

Design implication: GitHub itself is a legitimate writer of issue status. A SOP cannot claim exclusive ownership of status, and should not fight native automation. It should read native status and set it explicitly only when the native events do not produce the desired state.

## Issue types

- Default types: `Task`, `Bug`, `Feature`.
- Issue types and issue fields became generally available for repositories owned by personal accounts on 2026-11-11.
- A personal account can create at most 25 issue types.
- Repository-level read: `GET /repos/{owner}/{repo}/issue-types`.
- Personal-account management: `GET/POST /user/issue-types`, `PUT/DELETE /user/issue-types/{id}`; read requires `read:user`, writes require `user` scope.
- GraphQL: `Repository.issueTypes`, `Issue.issueType`, `createIssueType`, `updateIssueType`, `deleteIssueType`, `updateIssueIssueType`.
- Assignment: `CreateIssueInput.issueTypeId`, `UpdateIssueInput.issueTypeId`, or the dedicated mutation.
- Types are owner-level. The kit should not require creating custom types; default types plus labels for sub-kind are enough for the MVP.

## Issue fields

- Issue fields are owner-level structured metadata. They became generally available for personal accounts on 2026-11-11.
- A personal account can create at most 25 issue fields.
- Supported types: text, number, date, single select, multi select.
- Default fields: `Priority`, `Effort`, `Start date`, `Target date`.
- Fields can be pinned to issue types or available on untyped issues.
- Visibility: `restricted` (owner and repository collaborators) or `all` (everyone who can see the issue).
- Personal-account endpoints:
  - `GET /user/issue-fields` — `read:user`
  - `POST /user/issue-fields` — `user`
  - `PATCH /user/issue-fields/{id}` — `user`
  - `DELETE /user/issue-fields/{id}` — `user`
- Issue field values:
  - `GET/POST/PUT /repos/{owner}/{repo}/issues/{number}/issue-field-values`
  - `DELETE /repos/{owner}/{repo}/issues/{number}/issue-field-values/{field_id}`
  - Add/replace/delete require push access to the repository.
  - Single-select value is the option name; multi-select is an array of option names; date is ISO 8601; number is numeric.
- GraphQL: `Issue.issueFieldValues`, `Repository.issueFields`, `createIssueField`, `updateIssueField`, `setIssueFieldValue`, `updateIssueFieldValue`, `deleteIssueFieldValue`, `UpdateIssueInput.issueFieldUpdates`, `CreateIssueInput.issueFields`.
- This repository currently has zero fields. The current token lacks `read:user`, so owner-level field management cannot be probed further without a scope change.

Design implication: fields are a good native place for `Risk` (single select: Lightweight / Standard / High-risk) when the owner has configured them. The kit must not require `user` scope; labels are the fallback. Use one mode per repository, not both as independent sources.

## Labels and milestones

- Labels are repository-scoped, native, and writable with normal issue permissions.
- Labels are suitable for sub-kind (`refactor`, `debt`, `research`, `review`) and for `blocked` when a dependency alone is not enough for a view.
- Milestones are repository-scoped, group issues and PRs, show completion progress and due dates, and are optional for the MVP.
- A milestone with more than 500 open issues cannot be reprioritized by dragging.

## Sub-issues

- A parent can have up to 100 sub-issues and up to eight levels of nesting.
- An issue has at most one parent. Adding a second parent without replacing fails with `422`.
- Sub-issues can span repositories within the same owner.
- Parent progress is computed natively and shown in Projects and issue views.
- GraphQL: `Issue.parent`, `Issue.subIssues`, `Issue.subIssuesSummary`, `addSubIssue`, `removeSubIssue`, `reprioritizeSubIssue`, `CreateIssueInput.parentIssueId`.
- REST: `GET/POST /repos/{owner}/{repo}/issues/{number}/sub_issues`, `DELETE .../sub_issue`.
- Do not duplicate parent progress in a custom state. Derive views from the native relationship.

## Dependencies

- Native relationships: "blocked by" and "blocking".
- Displayed as a blocked icon on issue views and project boards.
- REST: `GET/POST /repos/{owner}/{repo}/issues/{number}/dependencies/blocked_by`, `DELETE .../blocked_by/{issue_id}`, `GET .../dependencies/blocking`.
- GraphQL: `Issue.blockedBy`, `Issue.blocking`.
- `gh` 2.46.0 does not expose the newer dependency flags; use REST or GraphQL.
- Current documentation does not state cross-repository semantics for dependencies. Treat cross-repo dependencies as unverified and out of MVP scope.
- Closing a blocker does not automatically start or unblock the dependent issue. Readiness must be recomputed; do not auto-start work.

## Projects

- Projects V2 is a planning layer over issues and PRs. It is GraphQL-only for reads/writes; the REST endpoints for ProjectV2 were not available in this probe.
- Scopes: reads require `read:project`; writes require `project`. The current token lacks both.
- GraphQL capabilities include:
  - `createProjectV2` (can link a repository at creation)
  - `linkProjectV2ToRepository`
  - `createProjectV2View` with `BOARD_LAYOUT`
  - `addProjectV2ItemById`
  - `updateProjectV2ItemFieldValue`
  - `createProjectV2IssueField`
- A project has a `Status` single-select field. A project can include items from one or more repositories depending on owner type and configuration; cross-repository behavior must be verified before being claimed.
- Built-in automations can set status on item added, issue/PR closed, PR merged, and other events.
- Project Status synchronization with issue status:
  - Same owner (organization or personal account) required.
  - Issue → project: a status change moves the item to the identically named option. Names match regardless of case, extra spaces, and emoji.
  - Project → issue: moving an item to a matching option changes the issue status and may close or reopen it.
  - Unmatched options do not change issue status.
  - The project's `Duplicate` option does not set issue status, because closing as duplicate requires identifying the duplicate issue.
  - Built-in workflows use the matching option when one exists.
  - Sync is off by default for new and existing projects. It is enabled in the project's Workflows menu under Statuses via "Sync with issue status". The current GraphQL schema exposes `ProjectV2Workflow` as readable but exposes only `deleteProjectV2Workflow`; no mutation to enable/update the workflow was found. Treat enabling sync as a one-time manual UI action unless a new API is verified.
  - If the project and issue are not owned by the same account, sync does not apply.

Design implication: Projects Status is only safe as a projection when sync is enabled. If sync is off, writing Project Status independently creates a second state source and must be refused by the SOP.

## Repository boards

- Repository saved views now support a board layout grouped by status, with drag-and-drop column updates.
- Boards support configurable columns, swimlanes, visible fields, and sorting.
- Issue status can be filtered with `status:`.
- GitHub Projects remain available for more advanced planning.
- No public API for creating or configuring repository saved views was found in this probe. `GET /repos/{owner}/{repo}/views` returned 404; the documented "views" endpoint appears to be traffic views, not boards.
- A compatible fallback may provide only a filtered issue list; it does not guarantee a board layout. Distinguish lifecycle, task-list, board, and verified-board capability.
- Design implication: a repository board is a zero-scope, native MVP board, but its creation is a one-time UI setup, not an API call. The kit can guide and verify status data, but cannot pretend to create the view programmatically.

## Pull requests, checks, merge, and close

- Closing keywords: `close`, `closes`, `closed`, `fix`, `fixes`, `fixed`, `resolve`, `resolves`, `resolved`.
- Keywords only apply when the PR targets the default branch. For other target branches, keywords are ignored and no link is created.
- Up to 10 issues can link to a PR, and up to 10 PRs can link to an issue.
- Required checks can be checks or commit statuses; all required checks must pass. Strict mode requires the branch to be up to date; loose mode permits merging without freshness.
- Rulesets aggregate; the most restrictive applicable rule wins. Required reviews and stale-approval dismissal are separate from status checks.
- Merge queues validate against the latest target branch plus queued PRs. Verify the final merge commit, not just the PR head.
- Actions `GITHUB_TOKEN` permissions: specifying any permission sets every omitted permission to `none`. Fork PRs generally cannot receive write tokens; `pull_request_target` is the exception and is security-sensitive.
- Artifacts and logs default to 90-day retention. They are not durable evidence.
- SHA-pinned Git links resolve only while the underlying object is reachable and a ref retains it. Deleting an unmerged branch can make its objects unreachable; merged history or a retained ref is the durable case.
- Design implication: after merge, verify PR `mergedAt`, merge commit SHA, target branch, required checks, and issue state/status. If the integration branch is not the default branch, closing keywords do not work; set `Done` explicitly with authorization.

## Concurrency and conditional writes

- The REST "Update an issue" documentation lists only `accept` as a request header and status codes 200, 301, 403, 404, 410, 422, 503. It does not document `If-Match`, `If-Unmodified-Since`, `412 Precondition Failed`, or ETag-based lost-update prevention.
- A live issue GET returns a weak ETag (`W/"..."`). The ETag is useful for cache validation, not for a conditional write guarantee.
- GraphQL mutations have no compare-and-swap input. `clientMutationId` is a client correlation id, not a concurrency token.
- GitHub automation and humans can change issue status independently of the execution owner.
- Git branch pushes do provide a real conditional update: a non-fast-forward push is rejected unless the writer fetches and reconciles. This is the strongest CAS available without adding a database or lock service.

Design implication:

- Do not claim atomic CAS for Issue body, status, type, fields, or labels.
- Use a single execution owner by convention, a pre-write read, a post-write read, and explicit conflict reporting. A residual race window remains.
- Put the recovery-necessary Task Manifest in Git, where branch ref updates provide CAS. The issue holds native state and a pointer to the manifest. The Task Manifest is not the task-status authority.
- Never force-push to resolve a conflict. Re-read, rebase, or create a new checkpoint; ask a human when two writers disagree.

## Capability matrix for v0.2

| Capability | MVP role | Availability / scopes | Notes |
|---|---|---|---|
| Issue status | Authoritative lifecycle state | Available; triage+; REST/GraphQL | Fixed seven statuses; native automation writes |
| Issue type | Primary classification | Available; repo read; management needs `read:user`/`user` | Defaults Task/Bug/Feature; custom types optional |
| Issue fields | Optional risk/priority metadata | Owner-level; values need push; management needs `read:user`/`user` | Use `Risk` field when configured; labels fallback |
| Labels | Sub-kind and fallback classification | Normal repo write | Do not maintain both fields and labels as sources |
| Sub-issues | Decomposition and parent progress | Available; 100/parent, 8 levels | Cross-repo within owner |
| Dependencies | Blocked-by/blocking | Available; REST/GraphQL | Cross-repo semantics unverified; no auto-unblock |
| Milestones | Optional grouping | Available | Not required for MVP |
| Projects | Optional advanced board | `read:project`/`project` | Status sync opt-in, manual UI toggle |
| Repository board | Default MVP board | UI saved view; no public API found | Native status columns; one-time setup |
| PR/checks/merge | Integration facts | Normal repo/PR permissions | Closing keywords default branch only |
| Actions | Verification facts | Least privilege; fork restrictions | Artifacts 90 days by default |

## Sources

- [About issue statuses](https://docs.github.com/en/issues/tracking-your-work-with-issues/learning-about-issues/about-issue-statuses)
- [Issue statuses and repository boards public preview](https://github.blog/changelog/2026-11-23-issue-statuses-and-repository-boards-are-in-public-preview/)
- [Issue statuses and repository boards preview improvements](https://blog.github.com/changelog/2026-12-10-issue-statuses-and-repository-boards-public-preview-improvements-public-preview/)
- [Issue types and fields for personal accounts](https://blog.github.com/changelog/2026-11-11-issue-types-and-fields-are-available-for-personal-accounts/)
- [REST: personal account issue fields](https://docs.github.com/en/rest/users/issue-fields?apiVersion=2026-03-10)
- [REST: issue field values](https://docs.github.com/en/rest/issues/issue-field-values?apiVersion=2026-03-10)
- [REST: personal account issue types](https://docs.github.com/en/rest/users/issue-types?apiVersion=2026-03-10)
- [Sub-issues](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/adding-sub-issues)
- [Issue dependencies](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/creating-issue-dependencies)
- [Projects](https://docs.github.com/en/issues/planning-and-tracking-with-projects/learning-about-projects/about-projects)
- [Projects API](https://docs.github.com/en/issues/planning-and-tracking-with-projects/automating-your-project/using-the-api-to-manage-projects)
- [Closing keywords](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/linking-a-pull-request-to-an-issue)
- [Rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets)
- [Actions permissions](https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions)
- [Artifact retention](https://docs.github.com/en/actions/managing-workflow-runs-and-deployments/managing-workflow-runs/downloading-workflow-artifacts)
- [Update an issue](https://docs.github.com/en/rest/issues/issues?apiVersion=2026-03-10)
