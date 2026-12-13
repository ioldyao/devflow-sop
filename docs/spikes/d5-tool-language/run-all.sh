#!/usr/bin/env bash
# D5 throwaway harness. Runs the same local fixtures through both spikes and
# compares normalized JSON. It performs no network or repository writes.
set -euo pipefail

root=$(cd "$(dirname "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

failures=0

run_case() {
  local name=$1
  shift
  local shell_out="$tmp/${name}.shell.json"
  local python_out="$tmp/${name}.python.json"
  local start end

  start=$(date +%s%N)
  "$root/shell/spike.sh" "$@" >"$shell_out"
  end=$(date +%s%N)
  local shell_ms=$(( (end - start) / 1000000 ))

  start=$(date +%s%N)
  python3 -I "$root/python/spike.py" "$@" >"$python_out"
  end=$(date +%s%N)
  local python_ms=$(( (end - start) / 1000000 ))

  local expected="$root/expected/${name}.json"
  local ok=1
  if ! diff -u "$expected" "$shell_out" >"$tmp/${name}.shell.diff"; then
    echo "FAIL $name (shell != expected)"
    cat "$tmp/${name}.shell.diff"
    ok=0
  fi
  if ! diff -u "$expected" "$python_out" >"$tmp/${name}.python.diff"; then
    echo "FAIL $name (python != expected)"
    cat "$tmp/${name}.python.diff"
    ok=0
  fi
  if [[ $ok -eq 1 ]]; then
    echo "PASS $name (shell ${shell_ms} ms, python ${python_ms} ms)"
  else
    failures=$((failures + 1))
  fi
}

run_case config-valid config "$root/fixtures/config-valid.json"
run_case config-unknown-field config "$root/fixtures/config-unknown-field.json"
run_case config-invalid config "$root/fixtures/config-invalid.json"
run_case capabilities capabilities "$root/fixtures/capabilities.json" "$root/fixtures/config-valid.json"
run_case issue-valid issue "$root/fixtures/issue-valid.json" "$root/fixtures/config-valid.json"
run_case issue-missing issue "$root/fixtures/issue-missing.json" "$root/fixtures/config-labels.json"
run_case writes writes "$root/fixtures/write-sequence.json"

# Malformed JSON: both implementations must fail without writing anything.
start=$(date +%s%N)
if "$root/shell/spike.sh" config "$root/fixtures/malformed.json" >/dev/null 2>"$tmp/malformed.shell.err"; then
  echo "FAIL malformed-json shell accepted invalid JSON"
  failures=$((failures + 1))
else
  end=$(date +%s%N)
  echo "PASS malformed-json shell rejected (exit nonzero, $(( (end - start) / 1000000 )) ms)"
fi
start=$(date +%s%N)
if python3 -I "$root/python/spike.py" config "$root/fixtures/malformed.json" >/dev/null 2>"$tmp/malformed.python.err"; then
  echo "FAIL malformed-json python accepted invalid JSON"
  failures=$((failures + 1))
else
  end=$(date +%s%N)
  echo "PASS malformed-json python rejected (exit nonzero, $(( (end - start) / 1000000 )) ms)"
fi

if [[ $failures -ne 0 ]]; then
  echo "RESULT: $failures failure(s)"
  exit 1
fi
echo "RESULT: all fixtures matched"
