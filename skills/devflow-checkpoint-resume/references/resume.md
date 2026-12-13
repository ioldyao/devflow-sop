# Resume rules

Resume is read-only by default.

## Evidence levels

1. `object_local`: the object exists locally.
2. `path_resolves_at_sha`: a regular file path resolves at the SHA.
3. `remote_ref_contains`: the live remote task ref declares a descendant.
4. `remote_recoverable_confirmed`: a controlled fetch or independent clone
   verified the checkpoint/document from the target remote.

A caller-supplied `--fetched-ref`, a local temporary ref, or a local object
mismatch is not proof of remote recoverability. Only an explicitly authorized
controlled fetch or independent clone may produce level 4 evidence.

## Local-only classification

Distinguish dirty worktree, a different checked-out branch, a local task ref
ahead/behind/diverged, and unknown state. A fresh clone on `main` is not
"unpushed task work". Only a dirty or ahead/diverged task ref is local-only.

## Manifest selection

Use the committed locator, then the default path, then bounded history
(default 50 relevant commits). A historical manifest is historical context
only. Unknown schema, identity mismatch, malformed locator, or suspicious
content stops; never downgrade to an older manifest.

## Recommendation

Report facts, blockers, and a limited recommended stage. Do not recommend
unconditional implementation when owner/handoff, manifest, recovery, evidence,
drift, or live-fact blockers exist. The Skill, not the tool, performs routing.
