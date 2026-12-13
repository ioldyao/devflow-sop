# Change note template

A Lightweight or existing-spec change note belongs in the issue/PR or a small
project-relative document. It is not a new spec by default.

```markdown
## Problem

## Fix / behavior change

## Why this is Lightweight or covered by the existing spec

## Acceptance

- [ ] Observable behavior → verification

## Verification

| Command/procedure | Result | SHA |
|---|---|---|

## Risks / deviations

## Evidence links
```

For an existing spec, link its path/SHA and state whether the behavior contract
changes. If it does, update the spec or obtain approval; do not hide a spec
change in a change note.
