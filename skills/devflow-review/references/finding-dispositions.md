# Finding dispositions

Every finding needs one terminal disposition:

| Disposition | Meaning |
|---|---|
| `fixed` | A change and a reproducing test/focused proof exist at the new HEAD. |
| `not a finding` | The finding is false or already satisfied; evidence is recorded. |
| `tracked follow-up` | Real but out of scope; a linked issue/decision exists. |
| `declined` | The finding is wrong, undesirable, or conflicts with approved direction; reason recorded. |

Rules:

- Critical/Important findings block readiness until fixed or explicitly
  dispositioned by the authorized decision-maker.
- Minor findings may be deferred with a record; they do not become silent
  omissions.
- The reviewer does not author the fix. The implementer fixes and returns a new
  HEAD; the reviewer verifies the new HEAD.
- Do not accept a finding merely because it is phrased confidently. Verify it
  against the codebase/spec.
- Do not create backlog noise for speculative or out-of-direction suggestions.
