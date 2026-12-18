# Project-local installation

Status: **implemented for project-local installation; local, isolated filesystem, clean-host Feature/Bug, and coexistence checks have evidence.** A01–A28 proposed verdicts are pending independent final acceptance; active board and High-risk merge are not claimed. See [`validation/issue-6-acceptance-plan.md`](validation/issue-6-acceptance-plan.md) and [`evidence/issue-6/`](evidence/issue-6/).

The MVP installs a fixed distribution into one project:

```text
.devflow/
  bin/devflow.py
  kit/devflow/
  distribution.json
  installation.json
  LICENSE
  THIRD_PARTY_NOTICES.md
  METADATA.json
  config.json                 # only after explicit init
.claude/skills/
  _shared/references/
  devflow-*/
```

It does not install globally, modify host settings, install plugins, edit `.gitignore`, or commit/push. Python 3.10+ standard library is required. `gh` is needed only for configured init and `doctor --online`.

## 1. Build a fixed distribution from source

There is no release artifact yet. From a reviewed local source checkout:

```bash
python3 -m devflow distribution build \
  --root . \
  --output /tmp/devflow-dist \
  --version 0.2.0 \
  --source-commit <full-40-hex-commit>
```

`--source-commit` must equal the repository's checked-out `HEAD`. The builder reads the exact Git commit tree, not the working directory; uncommitted or untracked payload changes cannot enter the artifact. It rejects symlinks, gitlinks, special files, and paths outside the payload allowlist. It does not fetch from the network or trust a moving branch. The result is a local fixed build, not a release claim.

Verify an existing distribution:

```bash
python3 -m devflow distribution verify \
  --root /tmp/devflow-dist \
  --version 0.2.0 \
  --source-commit <full-40-hex-commit> \
  --distribution-sha256 <independently-obtained-digest>
```

## 2. Preview and install

Dry run is the default; `--apply` is required for writes:

```bash
python3 -m devflow install \
  --project-root /path/to/project \
  --source /tmp/devflow-dist \
  --version 0.2.0 \
  --source-commit <full-40-hex-commit> \
  --distribution-sha256 <optional-independent-digest>

python3 -m devflow install ... --apply
```

The installer refuses an existing destination that is not already an unchanged owned file. Identical bytes without prior ownership are still a conflict. A same-pin fully verified installation is a no-op; a different pin or an incomplete/modified installation must use `upgrade`, not `install`. It creates files and the first Installation Manifest with no-clobber semantics, writes metadata last, and reports partial/unknown outcomes rather than claiming a transaction.

## 3. Initialize project policy separately

Install does not create `.devflow/config.json`.

Incomplete template:

```bash
python3 .devflow/bin/devflow.py init --template --apply --authorize-config
```

This writes `.devflow/config.template.json` and reports `initialized: false`. It does not create a valid project config.

Configured init uses read-only `gh` repository facts and requires explicit policy choices:

```bash
python3 .devflow/bin/devflow.py init \
  --repository owner/name \
  --integration-branch main \
  --lifecycle-authority native_status \
  --classification-mode native_fields \
  --risk-field Risk \
  --apply --authorize-config
```

The repository ID/full name come from the observed GitHub repository, not from local guesses. The generated object is validated by the existing config validator. Init never creates labels, fields, projects, or GitHub status changes, and never overwrites an existing config.

### Project CI policy

Project CI trigger and resource policy is declared in the host project's existing
rules/docs (for example `AGENTS.md`, `CLAUDE.md`, or project policy docs) and
its CI workflow files. DevFlow SOP reads these read-only; it does not require a
new config field, does not impose one CI policy, and must never edit host CI
configuration.

Different projects may run full CI on every PR, only on Ready, on selected
paths, on any task-branch push (with no PR), on a PR-branch push, or not at all.
Before any CI-triggering PR action or remote branch push, identify and report
the host policy and likely resource impact. Do not equate “no PR” with “no CI”.
This is an information check within existing operation authorization, not a new
permission gate: do not re-ask an authorization already covered. Missing policy
facts are reported; ask one focused factual question only when needed, and stop
if a known policy requires uncovered authorization. Ready PR and Merge Ready
remain independent states.

## 4. Doctor

Local, read-only:

```bash
python3 .devflow/bin/devflow.py doctor
```

It reports manifest/inventory/file consistency, independent-baseline state, config state, static Skill/reference links, journal state, and only locally observable host facts. It does not repair or write, and does not create target `__pycache__`. Supply `--baseline <distribution.json>` to compare against an independently obtained inventory.

Explicit read-only online capabilities:

```bash
python3 .devflow/bin/devflow.py doctor --online
```

This reuses the existing identity, auth-evidence, capability, config-validation, authority, and board reporting. It does not mutate GitHub or widen permissions. Repository board verification remains an external/Issue #6 fact.

## 5. Upgrade

Upgrade requires both the target distribution and an explicit prior baseline:

```bash
python3 .devflow/bin/devflow.py upgrade \
  --project-root /path/to/project \
  --source /tmp/devflow-dist-new \
  --version 0.2.1 \
  --source-commit <new-full-sha> \
  --prior-source /tmp/devflow-dist-old
```

Or `--prior-inventory <path>`. There is no silent fallback to the project-local inventory as independent proof. Only verified owned files are replaced; absent new files are created; removed owned files are deleted only after explicit preview and matching prior hashes. Modified files are preserved and prevent a complete-success claim.

Existing projects keep their pinned project-local kit. New distributions and CLI fixes are not applied automatically; run an explicit `upgrade` from a verified distribution and commit the result if the project tracks `.devflow`. A fresh clone keeps using the kit committed in that project until that explicit upgrade is performed.

## 6. Uninstall

```bash
python3 .devflow/bin/devflow.py uninstall \
  --project-root /path/to/project \
  --prior-source /tmp/devflow-dist-old
```

Only files whose path/role is allowed and whose current hash matches the trusted baseline are removed. Modified/unowned files, `.devflow/config.json`, Task Manifests, task docs, `AGENTS.md`, `CLAUDE.md`, settings, user Skills, and Git history are preserved. The preview lists affected parent directories; removal does not delete any directory, so empty managed directories and `.devflow` remain and the report says `directories_preserved: true`. If anything remains, the Installation Manifest and recovery journal are retained for a later explicit reconciliation.

## 7. Recovery after interruption

`.devflow/installation.pending.json` is a bounded operation journal, not ownership. If an operation is interrupted:

1. Do not delete or adopt ambiguous files.
2. Run `doctor`; it reports `operation_incomplete`.
3. Re-run the same operation with the same explicit pin only after inspecting the reported path states.
4. `planned`/`attempted` plus matching bytes is not creation proof; such a file remains `unknown`.

Explicit same-operation/same-pin recovery uses `--resume-journal` with `--apply`. Completed entries are re-verified and skipped; planned entries continue only when their pre-state still matches; attempted/unknown, user-modified, or conflicting states stop for manual resolution. Install, upgrade, and uninstall support journal-only completion after the payload and manifest state fully re-verify. Journal entries may not claim distribution metadata or duplicate a path, and a journal changed by another writer stops the operation instead of being overwritten.

## 8. Git and fresh clones

For reproducible project-local vendoring, commit the installed `.devflow/` payload/manifest and `.claude/skills/` tree together with the version/source pin. Commit `.devflow/config.json` only if the project intentionally versions policy; it contains no credentials. Do not commit `installation.pending.json`.

A fresh clone can use the committed vendored copy, or rebuild/re-obtain the fixed version and reinstall it. Neither path depends on the original machine directory. The installer never stages, commits, pushes, or edits ignore rules.

## 9. Limitations

- Python 3.10 was not available in this environment; the suite ran on Python 3.13.5.
- Claude Code discovery, invocation, and shared-reference access are not claimed until an isolated host test records them.
- Issue #6 evidence covers clean-host Feature/Bug delivery, fresh-agent continuation, coexistence probes and a proposed A01–A28 matrix; active repository board activation, Projects Status sync, High-risk merge/human approval, public-repo safety, additional hosts and physical cross-machine recovery remain blocked/unexecuted/not claimed.
- Hashes prove byte identity, not publisher authenticity; use a separately reviewed source revision/pin.
