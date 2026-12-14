# Independent review record retention

This file records what review evidence is actually retained. It is not a
substitute for a GitHub review artifact and does not claim more independence than
the available record supports.

| PR | Reviewed HEAD | Review verdict reported | Retained evidence | Retention/independence status |
|---|---|---|---|---|
| Fixture #6 | `af132866b6e8f425ca4c479d6e77bd9582ea90d3` | PASS, no Critical/Important | Issue #1 comment at 2026-12-14T08:22:00Z, before merge 08:22:38Z | Reviewer identity/record retained in Issue; separate context |
| Fixture #7 | `f520317935470c8d8a2c24fbd1d6fb1c8269e9e3` (final); initial BLOCK at `e137763...` | PASS at final HEAD | Reviewer output recorded in the execution session only | **Self-attested; no GitHub review/comment artifact retained** |
| Fixture #9 | `243b25364864c4535ee33ca79a38b12e36afbbfd` | READY at exact HEAD | Reviewer output and CI facts recorded in the execution session only | **Self-attested; no GitHub review/comment artifact retained** |
| Fixture #12 (Issue #10) | `8ec57f6e30f5b1f64e7e7ff13fbd50e0f08c0e6b` | PASS at exact HEAD | Reviewer output and CI facts recorded in the execution session only | **Self-attested; no GitHub review/comment artifact retained** |
| Fixture #13 | `92da0b1e46d993a42cfc8bdc53dd90ca3be9fe18` | PASS at exact HEAD | Issue #11 comment at 2026-12-14T11:07:14Z, before merge 11:09:13Z; dispositions posted | Reviewer output retained in Issue; separate context |

## Consequence

The fixture merge-authorization mapping must distinguish:

- PRs #6 and #13: review evidence is retained on the Issue before merge.
- PRs #7, #9 and #12: an independent-context review was reported by the
  execution session, but no reviewer-authored GitHub review/comment or
  transcript is retained. Those claims are **self-attested with independence
  unverified**; they are not sufficient by themselves to treat A08 as fully
  evidenced.

No review record was fabricated or backdated. CI, merge commits, exact HEADs and
Issue closes remain independently verifiable; only the review-retention condition
is incomplete for those three PRs.
