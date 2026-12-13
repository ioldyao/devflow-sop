# D5 — deterministic tool language

Status: **APPROVED** on 2026-12-13 at review HEAD `0d8452d45bda45e0eff897331b6ea78d17b7ddb5`.
Scope: Issue #2 Slice A deterministic tooling. Slice B writes, installation, and
remote write tests remain separately gated.

## Context

The approved v0.2 design left the deterministic-tool language open. The
candidates were POSIX shell + `git`/`gh`/`jq` and Python 3 standard library. A
bounded local spike compared both on capability reporting, issue-state
normalization, config validation, permission gaps, pagination, unknown results,
and partial-write reporting.

## Decision

Use **Python 3 standard library** for the deterministic tools.

- Minimum Python version: **3.10**.
- The implementation was tested on Python **3.13.5** on WSL2. Python 3.10 is the
  declared minimum because the code uses only 3.10-compatible language and
  standard-library features; lower versions were not executed.
- No third-party Python packages.
- No web framework, general CLI framework, Provider/Adapter framework, database,
  central scheduler, or background runtime.
- Shell may be used only for thin host wrappers that contain no config, JSON,
  state, permission, or lifecycle logic.
- Skills remain responsible for semantic engineering judgment. Python supplies
  deterministic reads, validation, normalization, permission evidence, and
  read-back evidence.

## Evidence

- [Spike experiment](../spikes/d5-tool-language/README.md)
- [Actual results](../spikes/d5-tool-language/results.md)

Observed on the local WSL2 host:

- Seven fixture comparisons passed in three runs; malformed JSON was rejected by
  both candidates.
- Shell 7–9 ms and Python 26–32 ms per invocation.
- Shell 219 lines and Python 369 lines.
- The shell version was denser and exposed a jq array-iteration defect during
  development; Python provided clearer control flow, error handling, and test
  seams.

The result is a language decision, not a platform certification. It does not
establish Windows-native behavior or live GitHub API correctness.

## Rationale

- Config/schema validation, identity resolution, capability normalization, and
  conflict/unknown-result reporting are nested JSON/control-flow problems where
  Python is easier to review and unit-test.
- Python's startup cost is not material for occasional, human-authorized reads.
- Python avoids adding `jq` as an extra runtime dependency, while `gh`/`git`
  remain required for GitHub transport in either option.
- A single implementation avoids the maintenance cost of two production paths.

## Constraints and consequences

- The D5 spike source remains under `docs/spikes/d5-tool-language/` as historical
  experiment evidence. It is not production code and must not be imported by the
  published tools.
- Do not copy the spike source directly into production; Slice A is a separate,
  reviewed implementation.
- Do not maintain a parallel shell implementation.
- The deterministic layer must not encode semantic readiness, duplicate
  judgment, risk analysis, or engineering acceptance.
- The implementation must cover the S1–S5 regression constraints recorded in
  `docs/implementation/slice-a.md`.

## Limitations

- One WSL2 host, one developer, small fixtures.
- Python 3.10 was not executed; 3.13.5 was.
- No Windows-native test.
- No live GitHub API behavior in the spike; Slice A adds read-only live probes.
- No remote writes, test repository, or D10 authorization.

## Superseding / follow-up

This record resolves the D5 gate. It does not authorize Slice B, installation,
checkpoints, or remote write tests. Future changes to the language or minimum
version require a new decision record.
