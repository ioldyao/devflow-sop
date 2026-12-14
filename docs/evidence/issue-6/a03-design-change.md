# A03 design-change evidence (Issue #11)

Scenario ID: A03-issue6-20261214. This is a partial execution of A03 using the
Standard Issue #11 JSON-output task.

## Revisions

| Revision | SHA | State |
|---|---|---|
| Plan v1 | `8495b91768fbfe00d8654903f9b19a83484ba61d` | PART 1 only: `list --json`; approved for that boundary |
| Implementation at v1 | included in `8495b91` | PART 1 code/tests; its validation is historical only |
| Plan v2 | `af824cae4cd4f010a0597d08f30954d80e646183` | Supersedes plan v1; both `list --json` and `search --json`; re-approved |
| Integrated revision | `4baf5d5dbf2771b57645a9c67d1ad0e9938cc488` | Plan v2 implementation + current main; 32 tests OK |
| Final checkpoint/manifest HEAD | `92da0b1e46d993a42cfc8bdc53dd90ca3be9fe18` | Manifest-only commit; fresh verification 32 tests OK |

## What was observed

1. Plan v1 was approved and partially implemented; Issue #11 was moved to
   `In review` for that boundary.
2. Plan v2 explicitly marks plan v1 superseded and states that validation at
   `8495b91` is stale/invalidated. It expands the contract to both commands.
3. The Issue status was set back to `In progress` through the devflow CLI with a
   canonical snapshot recording the design change.
4. The full suite was re-run at `4baf5d5` and at final HEAD `92da0b1`: 32 tests,
   OK, exit 0.
5. Fresh recovery at final HEAD reported `EVIDENCE_STALE`, because the manifest's
   recorded validation SHA is `4baf5d5` while the live HEAD is the manifest commit
   `92da0b1`; it did not treat the older validation as current.

## Limits

- No PR or CI existed for plan v1, so "stale review/CI invalidation" could not be
  exercised as a real event; only stale validation and the design revision were
  invalidated.
- The re-approval is recorded as an execution-owner/human authorization in the
  plan and task record, not as a native GitHub review approval.
- A03 remains **partial**, not passed. It does not claim full Standard design-change
  coverage beyond the Issue #11 record.
