# D5 results — shell + jq vs Python 3 stdlib

Date: 2026-12-13
Status: experiment complete; recommendation only. No production code, remote
writes, test repository, or GitHub API calls were performed.

## Environment

| Item | Value |
|---|---|
| Host | WSL2, Linux 6.6.87.2-microsoft-standard-WSL2 |
| Shell | GNU Bash 5.2.37 |
| JSON tool | jq 1.7 |
| Python | Python 3.13.5 (`python3 -I`) |
| GitHub CLI | gh 2.46.0 (not invoked by the spike) |
| Git | not invoked by the spike |

## Actual result

Three final runs of `./run-all.sh` passed all seven fixture comparisons and
rejected malformed JSON in both implementations.

```text
PASS config-valid (shell 8 ms, python 27 ms)
PASS config-unknown-field (shell 8 ms, python 29 ms)
PASS config-invalid (shell 8 ms, python 26 ms)
PASS capabilities (shell 9 ms, python 30 ms)
PASS issue-valid (shell 9 ms, python 28 ms)
PASS issue-missing (shell 9 ms, python 28 ms)
PASS writes (shell 8 ms, python 26 ms)
PASS malformed-json shell rejected (exit nonzero, 8 ms)
PASS malformed-json python rejected (exit nonzero, 26 ms)
RESULT: all fixtures matched
```

Across the three runs, shell took 7–9 ms and Python took 26–32 ms per
invocation. These are single-process wall-clock times on this WSL2 host,
including interpreter startup and fixture load. They are not a throughput
benchmark.

## Size and dependencies

| Measure | Shell + jq | Python 3 stdlib |
|---|---|---|
| Implementation lines | 219 | 369 |
| Harness lines | 78 | shared |
| Expected-output files | 7 | shared |
| Runtime dependencies | Bash, jq, coreutils | Python 3 only |
| Third-party packages | none | none |
| Network / credentials | none | none |
| Windows-native | not tested; needs WSL/Git Bash + jq | not tested; portable where Python 3 exists |

The shell implementation is shorter in lines but denser: most behavior is
encoded in jq filters. The Python implementation is longer because it names the
steps, but the control flow is easier to review and test.

## Comparison

| Criterion | Shell + jq | Python 3 stdlib | Observation |
|---|---|---|---|
| Correctness on fixtures | Pass | Pass | Both matched `expected/` after fixes |
| Readability | Low for nested logic | Medium | jq filters compress validation and conflict rules |
| Testability | Fixture diff; hard to unit-isolate filters | Functions can be unit-tested directly | Python has the lower test seam cost |
| Error handling | jq parse errors and filter failures; exit code varies by failure | Explicit exceptions; clean `error:` message after fix | Python's initial traceback was replaced with a clean error |
| JSON safety | Good when filters are simple | Good for arbitrary nesting | Both are safe; shell becomes harder to audit as rules grow |
| Startup cost | 7–9 ms | 26–32 ms | Shell wins by ~20 ms; not material for occasional commands |
| Dependencies | Bash + jq | Python 3 | jq is an extra binary; Python is an extra runtime |
| Windows/WSL | WSL/Git Bash + jq needed | Python 3 needed; no shell-specific path | Neither was tested Windows-native |
| Contribution barrier | Requires jq fluency | Requires Python fluency | Python is the more common maintenance skill for this logic |
| Failure-mode clarity | jq exits nonzero; stderr is terse | Clean error message after the fix | Python easier to make user-facing |

## Findings

1. **Both candidates are technically correct at this size.** The fixtures cover
   capability normalization, native/label authority, missing fields, multiple
   lifecycle labels, pagination, permission gaps, unknown write results, and
   partial writes. Neither candidate needed a database, daemon, or framework.

2. **The shell version exposed a real jq hazard.** An early unknown-field check
   produced `unknown field: []` because `keys - allowed` returns an array and
   the following pipe applied to the array as a whole instead of its elements.
   The fix is small, but the failure is easy to miss in review. Nested
   validation/conflict logic would compound this risk.

3. **Python's startup cost is real but not decision-changing.** The shell saves
   roughly 20 ms per invocation on this host. These are occasional,
   human-authorized operations; correctness and reviewability matter more.

4. **Python gives the better test seam.** The spike's Python functions can be
   called directly by unit tests; the shell implementation must be tested by
   invoking the whole script and diffing output. Both are deterministic, but
   Python makes it easier to test one rule at a time.

5. **Neither candidate removes the `gh`/`git` dependency.** The spike mocks
   transport, so language choice does not change the need for authenticated
   GitHub access. `gh` remains the single auth/transport path.

6. **Windows-native remains unverified.** This machine is WSL2. A Windows-native
   user would need WSL or a Bash/jq environment for the shell option. Python 3
   stdlib avoids the shell/jq requirement but still requires Python.

## Recommendation

**Use Python 3 standard library for the deterministic tools.** Keep the
production surface small and explicit: config validation, capability
normalization, issue-state normalization, and write-result classification. Do
not introduce a package manager, third-party dependency, plugin system, or
general CLI framework.

Shell remains acceptable only for thin host wrappers where it adds no JSON or
state logic. Do not maintain the shell spike as a second implementation. The
Python spike is also not production code; Slice A implementation must be a
separate, reviewed change.

This recommendation is for independent review. It does not by itself authorize
implementation, a test repository, or remote writes.

## Limitations

- Small fixture set, one host, one developer.
- No live GitHub API, auth-method matrix, rate-limit, pagination-cursor, or
  Projects behavior.
- No Windows-native run.
- No performance claim beyond the observed startup times.
- Expected outputs encode this spike's simple contract, not a production schema.
