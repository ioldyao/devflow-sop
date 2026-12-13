# Partial and unknown outcomes

Report the durable boundary explicitly. Never claim a transaction.

| Situation | Boundary | Reporting |
|---|---|---|
| Preflight/index/commit failure | none or prior local | `confirmed_failure`; no remote claim |
| Code commit succeeds, manifest fails | code-only local | `partial_success`; stop before push |
| Manifest committed, push not authorized | local | report local checkpoint and push digest |
| Push rejected / remote head changed | local | `confirmed_failure`; stop and re-plan |
| Push response unknown, post-read matches | remote | confirmed durable checkpoint |
| Push response unknown, post-read does not confirm | local/unknown | `unknown`; no recovery claim |
| Push succeeds, Issue update fails/unknown | remote | report `ISSUE_DRIFT`; Git remains recoverable |
| Handoff persistence fails | prior local | pending state remains; retry with authorization |

Do not auto-retry, reset, clean, rebase, force-push, or silently repair the
user's worktree. A failed tracker update never erases a Git checkpoint.
