#!/bin/sh
# Prove the scanners still catch a NEW finding (bramblestack Engineering
# Foundation, v2.1.6, AC-82). Semgrep runs with newer versions of three packages
# than it says it supports (tools/scanners/pyproject.toml), so "no findings" must
# never quietly mean "not scanning". This plants a fresh Semgrep finding and a
# fresh secret in a temp folder, outside the checkout, and fails unless each
# scanner refuses its plant.
#
# A scanner counts as having caught it only when it exits 1 AND names the
# finding, so one that is missing or crashes fails this script instead of
# passing it. It proves the rules still fire; whether every path of the repo is
# still scanned is the reviewer's check of .semgrepignore.
#
# SEMGREP and GITLEAKS name the commands (default: semgrep and gitleaks on PATH);
# each may be several words, such as "uv run --locked --project tools/scanners
# semgrep". Run from the repo root.

set -u

semgrep_cmd=${SEMGREP:-semgrep}
gitleaks_cmd=${GITLEAKS:-gitleaks}
work=$(mktemp -d "${TMPDIR:-/tmp}/scanners-still-catch.XXXXXX") || exit 1
trap 'rm -rf "$work"' EXIT
status=0

# catches <expected text> <command...>: true when the command exits 1 and says the text.
catches() {
    expected=$1
    shift
    "$@" >"$work/out.txt" 2>&1
    code=$?
    [ "$code" -eq 1 ] && grep -q -- "$expected" "$work/out.txt"
}

expect_caught() {
    name=$1
    shift
    if catches "$@"; then
        echo "scanners-still-catch: $name caught the new finding"
    else
        echo "scanners-still-catch: $name did not catch the new finding (exit $code):" >&2
        cat "$work/out.txt" >&2
        status=1
    fi
}

# Self-check: a command that fails without naming the finding must not count.
if catches "dangerous-subprocess-use-audit" sh -c 'exit 1'; then
    echo "scanners-still-catch: the check itself is broken" >&2
    exit 1
fi

mkdir "$work/semgrep" "$work/gitleaks"
printf 'import subprocess\nimport sys\n\nsubprocess.run(sys.argv[1:])\n' >"$work/semgrep/new.py"
# A fresh random value each run, so no fixed secret-shaped string lives in this
# file. It has a GitHub token's shape, which gitleaks' rule for that matches
# every time; a random value under its generic rule slipped through about 1 run
# in 25 (Launchpad, pull request #10). A finite read: git runs the pre-push hook
# with SIGPIPE ignored, and tr on an endless /dev/urandom then never stops.
value=$(head -c 600 /dev/urandom | LC_ALL=C tr -dc 'A-Za-z0-9' | head -c 36)
printf 'token = "ghp_%s"\n' "$value" >"$work/gitleaks/new.py"
# A settings file beside it that allows everything, which gitleaks would read on
# its own; CI's and the hook's --config must still win (v2.1.10, AC-103).
printf '[allowlist]\npaths = [".*"]\n' >"$work/gitleaks/.gitleaks.toml"
defaults=$(dirname "$0")/gitleaks-defaults.toml

# The commands may be several words, so they are left unquoted on purpose.
# shellcheck disable=SC2086
expect_caught "Semgrep" "dangerous-subprocess-use-audit" \
    $semgrep_cmd scan --config .semgrep --metrics off --error --quiet "$work/semgrep"
# "leaks found: 1" or more; "no leaks found" must not count.
# shellcheck disable=SC2086
expect_caught "gitleaks" "leaks found: [1-9]" $gitleaks_cmd dir "$work/gitleaks" --redact --no-banner --config "$defaults"

exit "$status"
