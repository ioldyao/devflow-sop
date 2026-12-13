# D5 bounded spike — deterministic tool language

Status: **throwaway experiment**, not production code. This directory is decision
evidence for D5. It must not be imported by the published skills/tools, and it is
not a second implementation to maintain.

## Question

Should the deterministic tools use POSIX shell + `git`/`gh`/`jq`, or Python 3
standard library?

## Scope

Both implementations read the same local JSON fixtures and produce the same
normalized JSON for four representative operations:

1. Capability report: native-feature states, authority mode, board levels,
   permission evidence, and warnings.
2. Normalized issue state: native status or lifecycle labels, type, risk,
   dependencies, sub-issues, and bounded pagination.
3. Project config validation: schema, required fields, enums, unknown fields,
   and malformed JSON.
4. Conflict/partial-write reporting: confirmed success/failure, partial success,
   unknown result, missing permission, temporary failure, and no blind retry.

No network calls, no `gh`/`git` invocation, no remote writes, no test repository,
and no production credentials are used. The fixtures are saved outputs, not live
GitHub responses.

## Layout

| Path | Purpose |
|---|---|
| `fixtures/` | Input fixtures, including one intentionally malformed JSON file |
| `expected/` | Canonical expected output for each fixture case |
| `shell/spike.sh` | POSIX shell + `jq` implementation |
| `python/spike.py` | Python 3 standard library implementation |
| `run-all.sh` | Runs both, compares each to `expected/`, and reports timings |
| `results.md` | Actual results, comparison, and recommendation |

## Reproduce

Requirements: Bash, `jq`, Python 3. The spike does not require a virtualenv,
package manager, `gh`, or `git`.

```bash
cd docs/spikes/d5-tool-language
./run-all.sh
```

Expected: every fixture case passes and malformed JSON is rejected by both
implementations. The harness performs no writes.

## Important limits

- One developer, one WSL2 machine, small fixtures. This is not a benchmark or a
  platform-compatibility certification.
- Windows-native execution was not tested. Shell + `jq` would need WSL or a
  compatible Bash environment; Python 3 stdlib is portable where Python exists.
- The fixtures do not exercise real GitHub API behavior, rate limits, auth
  methods, pagination cursors, or Projects. Those belong to later mocked/remote
  test stages.
- The expected outputs encode this spike's simple contract. They are not a
  proposed production schema.

## Result

See [results.md](results.md). The recommendation is **Python 3 standard library
for deterministic tools**, with shell reserved for thin host wrappers only if
needed. This is a recommendation for independent review, not an approved D5
decision record.
