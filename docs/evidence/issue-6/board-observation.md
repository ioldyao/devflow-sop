# Native repository Board observation and minimal acceptance

Date: 2026-12-14. Fixture: `ioldyao/devflow-mvp-acceptance-20261214T075036Z-7779`
(id `1495991117`, node `R_kgDOWSsDTQ`).

## Human observation vs API fact

The facts in this section are the user's manual GitHub Issues UI observation,
not an API capability result. The tool's API probe still reports
`board_available: unknown` / `board_verified: false`; it must not be used to
contradict the human observation, and the human observation must not be
presented as API-discovered.

Observed in the fixture's GitHub Issues UI:

- Navigation: Issues → Views.
- A Shared Saved View exists.
- Create view is available.
- Layout supports **Board Preview**.
- Column by is **Status**.
- Columns displayed: **Backlog, Todo, In progress, In review, Done**.
- High-risk Issue #3 is in **Todo** (not moved).
- The Done column shows 7 completed tasks.

Shared View configuration as observed:

```text
Title: DevFlow Board
Visibility: Shared
Filter: is:issue
Layout: Board
Column by: Status
```

This is a native repository Issues Board Preview (Saved View), not a GitHub
Project. No Project was created and no `read:project` scope was requested.

Still unverified:

- the saved Board URL;
- bidirectional card/status synchronization;
- whether a CLI status update moves the card to the matching column;
- whether dragging a card is read back by the CLI as the updated native status.

A09/A27 therefore remain **blocked/partial**, not passed. No Board URL, column
movement or drag result is fabricated.

## Minimal bidirectional acceptance test

A disposable low-risk test Issue was created separately and intentionally not
the High-risk Issue #3:

- Issue: `#14` — "Board native status sync check (low risk)"
- URL: `https://github.com/ioldyao/devflow-mvp-acceptance-20261214T075036Z-7779/issues/14`
- Native status baseline read by the installed CLI: `Todo`; assignee `ioldyao`.

Human action required (do not move Issue #3):

1. Open the `DevFlow Board` view and confirm Issue #14 appears in the **Todo**
   column.
2. Drag Issue #14 from **Todo** to **In progress**.
3. Run:
   `python3 .devflow/bin/devflow.py status --issue 14 --repo-root <fixture-clone> --json`
   and record the native status/`updated_at`; expected read-back: `In progress`.
4. Run an explicitly authorized CLI status update, e.g. to `In review`, and
   record the pre/post `updated_at` and body hash:
   `python3 .devflow/bin/devflow.py issue update --issue 14 --status "In review" --authorize --json`
5. In the Board UI, observe whether the card moved to the **In review** column
   and record the observation separately from the API/CLI fact.
6. Confirm no Project Status field was written and no second status store was
   maintained.

Evidence to record: board URL, before/after native status, CLI output, human
observation, whether card movement matched, and any divergence. Until all steps
are observed, A09/A27 stay blocked/partial.
