# Partial and unknown outcomes

Report the durable boundary explicitly. Never claim a transaction.

| Situation | Boundary | Reporting |
|---|---|---|
| Preflight/index/commit failure | none or prior local | `confirmed_failure`; no remote claim |
| Code commit succeeds, manifest fails | code-only local | `partial_success`; stop before push |
| Manifest written but not committed | prior local | report `manifest_written`, no manifest SHA |
| Manifest committed, scope/verification fails | local | preserve actual manifest commit |
| Manifest committed, push not authorized | local | report local checkpoint and push digest |
| Push rejected / remote head changed | local | `confirmed_failure`; stop and re-plan |
| Push response unknown, post-read matches | remote | confirmed durable checkpoint |
| Push response unknown, post-read does not confirm | local/unknown | `unknown`; no recovery claim |
| Push succeeds, post-read fails | local/unknown | keep push result; remote state unknown |
| Push exception/timeout, actual target at source | remote/command-unknown | record target-confirmed write; command result remains unknown |
| Push succeeds, artifacts unreachable | remote | checkpoint durable; no full-recovery claim |
| Push succeeds, recovery context incomplete | remote | checkpoint durable; no full task-recovery claim |
| Push succeeds, Issue update fails/unknown | remote | report `ISSUE_DRIFT`; Git remains recoverable |
| Handoff persistence fails | prior local | pending state remains; retry with authorization |

Report the actual observed commit/manifest/remote SHAs, attempted and
not-attempted operations, and unknown state. A commit SHA that was created is
reported even when scope verification fails afterward. Never replace these
facts with a generic exception.

Do not auto-retry, reset, clean, rebase, force-push, or silently repair the
user's worktree. A failed tracker update never erases a Git checkpoint.
