# A12 deterministic failure boundary evidence

Scenario ID: A12-issue6-20261214. This records the existing deterministic
failure-injection evidence and explicitly distinguishes it from a live GitHub
outage/403.

## Push succeeded, tracker update failed

Command:

```text
python3 -m unittest tests.test_checkpoint_apply.CheckpointApplyTests.test_tracker_failure_after_remote_checkpoint_is_reported_not_erased -v
```

Observed: 1 test, OK, exit 0. The test uses a real local Git fixture remote and
injects a tracker failure after checkpoint persistence/push. It asserts the
remote checkpoint remains the durable boundary and the tracker failure is not
erased/claimed successful. It is deterministic local failure injection, not an
actual GitHub HTTP failure.

## Missing auth / offline classification

Command:

```text
python3 -m unittest tests.test_transport.FailureClassificationTests.test_auth_failure -v
```

Observed: 1 test, OK, exit 0. Deterministic classifier cases cover HTTP 401 →
`AUTH_MISSING`, 403 → `PERMISSION_DENIED`, 404 → `NOT_FOUND`, 429 →
`RATE_LIMITED`, 503 → `TEMPORARILY_UNAVAILABLE`, and DNS failure → `OFFLINE`.
This verifies classification behavior, not a live revoked token or offline host.

## Actual acceptance checkpoint mapping

- Feature #1 real GitHub checkpoint: implementation `a13c6bb...`, manifest/handoff
  remote HEAD `af132866...`.
- High-risk Issue #3 real GitHub design checkpoint: design `8379377...`, manifest
  remote HEAD `d355539...`; later revised design checkpoint is `3716fe6...`.
- Issue #11 Agent A/B checkpoint: code `8495b91...`, remote manifest
  `8ff3e76...`; final Agent B checkpoint later `92da0b1...`.

These real pushes prove the success path. The deterministic test above proves the
post-push tracker-failure reporting path. No live GitHub 403/timeout, revoked
authentication, or offline interruption was injected; those remain unexecuted
live scenarios.
