# Native repository Board observation and minimal acceptance

Date: 2026-12-14 (final observation added after the CLI status update).
Fixture: `ioldyao/devflow-mvp-acceptance-20261214T075036Z-7779`
(id `1495991117`, node `R_kgDOWSsDTQ`).

## Human observation vs API fact

The tool's API probe still reports `board_available: unknown` /
`board_verified: false`; repository boards are UI-created and not
API-discoverable. That API limitation is unchanged.

The user's manual GitHub Issues UI observation is separate from the API fact. It
provides **`board_available: true`** and **`board_verified: true` for the core
status display linkage scope**. These flags are human-UI evidence, not an API
discovery result.

Final observed Board, after the user refreshed it following the CLI update:

- Navigation: Issues → Views.
- A Shared Saved View exists and displays normally.
- Create view is available.
- Layout supports **Board Preview**.
- Column by is **Status**.
- Filter: `is:issue`.
- Columns and counts:
  - Backlog: **0**
  - Todo: **1** — Issue #3 (High-risk; not moved)
  - In progress: **0**
  - In review: **1** — Issue #14 (Board native status sync check, low risk)
  - Done: **7**

Shared View configuration as observed:

```text
Title: DevFlow Board
Visibility: Shared
Filter: is:issue
Layout: Board
Column by: Status
```

This is a native repository Issues Board Preview (Repository Saved View), not a
GitHub Project. No Project was created and no `read:project` scope was requested.

## Verified status display linkage

The low-risk Issue #14 was used; the High-risk Issue #3 was not moved.

1. Baseline: CLI read Issue #14 native status as `Todo`.
2. The user changed the Native Status from `Todo` to `In progress` through the
   **Issue detail page**. This was not a Board card drag and is **not** recorded
   as drag acceptance.
3. CLI read back `In progress` with the fixture-matching config:
   - `updated_at`: `2026-12-14T12:15:18Z`
   - `body_sha256`: `8bd25f49e3dbc2b3211be6cf52e869613ca96d9e9f8f5950e20c7c44c1aa657b`
   - exit 0.
4. One explicitly authorized CLI update changed only the native status to
   `In review`, guarded by the pre-read `updated_at` and body hash:
   `issue update --issue 14 --status "In review" --expect-updated-at ... --expect-body-sha256 ... --authorize --json`
   - exit 0; `outcome: confirmed_success`; `pre_read.status: In progress`;
     `evidence.issue.status: In review`; `verified: ["status", "state"]`.
   - post `updated_at`: `2026-12-14T12:16:50Z`.
5. GitHub API independently read Issue #14 as `In review` (`status.id=8`,
   `category=started`) with the same `updated_at`.
6. The user refreshed the Board and observed Issue #14 in the **In review**
   column, with the counts above. The High-risk Issue #3 remained in **Todo**.

This verifies the core **native status → Board column display** linkage: a CLI
native-status update is visible in the Repository Saved View after refresh.

## Still unverified / not claimed

- **Board drag write-back**: dragging a card and reading the resulting native
  status was not tested. The manual `In progress` step was an Issue-detail-page
  edit, not a drag; it is not drag acceptance.
- **API auto-discovery of the repository board**: still unknown/unverified; the
  `board_available`/`board_verified` flags above are human-UI evidence only.
- **Projects Status sync (A25)**: not tested; no `read:project` scope; A25 stays
  blocked.
- **Saved Board URL**: not recorded.
- **Divergence injection**: not tested.
- **A27 alternate setups**: no-board, missing-native-status, and
  Projects-without-sync cases were not executed.

A09 and A27 therefore remain **partial**. A01's board-observation requirement is
now met (the active native board was observed and issues appear in the correct
status columns), so the proposed A01 verdict moves to **passed** with the
manual-UI/API-discovery limitation. No drag result, Board URL, Project Status or
API discovery is fabricated.

## Minimal acceptance test result

- Native status display linkage: **verified** (CLI update → GitHub API read-back
  → refreshed Board column).
- Board drag write-back: **not tested**.
- Projects sync / A25: **not tested/blocked**.
- API board auto-discovery: **not verified**.
- No Project, `read:project` scope, account/org resource, or second status store
  was created.
