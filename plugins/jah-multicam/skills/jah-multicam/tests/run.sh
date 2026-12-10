#!/usr/bin/env bash
# Runs the beats_from_transcript.py adapter against each fixture case and
# diffs its stdout against the matching known-good expected-*.txt.
# Exits nonzero on any mismatch (missing python3, script crash, or diff).
#
# HARNESS failures (this script's own setup: mktemp, missing python3, missing
# fixture files) are reported as "HARNESS FAIL" and exit 2, distinct from
# ADAPTER failures (beats_from_transcript.py itself crashing or producing the
# wrong output), reported as "FAIL" and exit 1 -- so a broken test rig never
# reads as a broken adapter, or vice versa.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_DIR="$(dirname "$HERE")"
SCRIPT="$SKILL_DIR/scripts/beats_from_transcript.py"

harness_fail() {
  echo "HARNESS FAIL: $1" >&2
  exit 2
}

command -v python3 >/dev/null 2>&1 || harness_fail "python3 not found on PATH"
[ -f "$SCRIPT" ] || harness_fail "adapter script not found: $SCRIPT"

ACTUAL="$(mktemp)" || harness_fail "mktemp failed to produce a path"
[ -n "$ACTUAL" ] || harness_fail "mktemp returned an empty path"
[ -f "$ACTUAL" ] || harness_fail "mktemp path is not a usable file: $ACTUAL"
[ -w "$ACTUAL" ] || harness_fail "mktemp path is not writable: $ACTUAL"

DIFFOUT="$(mktemp)" || harness_fail "mktemp failed to produce a diff scratch path"
[ -n "$DIFFOUT" ] && [ -f "$DIFFOUT" ] && [ -w "$DIFFOUT" ] || \
  harness_fail "mktemp diff scratch path is not usable: $DIFFOUT"

trap 'rm -f "$ACTUAL" "$ACTUAL.err" "$DIFFOUT"' EXIT

# Each entry: name|fixture(relative to $HERE)|extra adapter args|expected file
CASES=(
  "clips-schema|fixture-words.json||expected-stdout.txt"
  "flat-schema|fixture-flat.json||expected-stdout.txt"
  "no-speech|fixture-empty.json|--video fixture-tiny.mp4|expected-nospeech-stdout.txt"
  "over-cap|fixture-overcap.json||expected-overcap-stdout.txt"
  "video-duration-probe|fixture-video-words.json|--video fixture-tiny.mp4|expected-video-stdout.txt"
)

fail_count=0

for case in "${CASES[@]}"; do
  IFS='|' read -r name fixture extra_args expected_name <<< "$case"

  FIXTURE="$HERE/$fixture"
  EXPECTED="$HERE/$expected_name"
  [ -f "$FIXTURE" ] || harness_fail "fixture not found for case '$name': $FIXTURE"
  [ -f "$EXPECTED" ] || harness_fail "expected file not found for case '$name': $EXPECTED"

  # shellcheck disable=SC2086 -- extra_args is a deliberate word-split flag list
  status=0
  ( cd "$HERE" && python3 "$SCRIPT" "$FIXTURE" $extra_args > "$ACTUAL" 2>"$ACTUAL.err" ) || status=$?

  if [ "$status" -ne 0 ]; then
    echo "FAIL [$name]: beats_from_transcript.py exited $status" >&2
    cat "$ACTUAL.err" >&2
    fail_count=$((fail_count + 1))
    continue
  fi

  if diff -u "$EXPECTED" "$ACTUAL" > "$DIFFOUT" 2>&1; then
    echo "PASS [$name]: stdout matches $expected_name"
  else
    echo "FAIL [$name]: stdout mismatch against $expected_name" >&2
    cat "$DIFFOUT" >&2
    fail_count=$((fail_count + 1))
  fi
done

if [ "$fail_count" -eq 0 ]; then
  echo "PASS: all ${#CASES[@]} cases matched"
  exit 0
else
  echo "FAIL: $fail_count of ${#CASES[@]} case(s) mismatched" >&2
  exit 1
fi
