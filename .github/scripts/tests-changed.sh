#!/bin/sh
# Fail a pull request that changes code without changing tests (bramblestack
# Engineering Foundation, non-negotiable 2).
#
# Reads changed paths, one per line, on stdin. Code is every changed file except:
# docs-only paths (the rule in docs-only.sh, next to this script), anything in a
# test folder, and any uv.lock, .github/workflows/ file or .github/dependabot.yml
# at any depth, so Dependabot's pull requests need no test change. If code changed
# and no test folder did, it names the code files and exits 1. An empty list
# exits 1 too (fail closed).
#
# The test folders are tests/ and any listed in .github/test-dirs, from the
# current directory: one folder per line from the repo root (e2e or web/tests).
# Everything from a # to the end of a line is a comment, and blank lines and
# carriage returns are ignored. An entry that isn't a plain folder path (., ..,
# a glob, an absolute path, a space) fails the check. That stops odd syntax,
# not a code folder: CI's gate check fails each added entry unless it names an
# ADR (exception: ADR-NNNN), so listing a folder is a recorded decision.

set -u

here=$(dirname "$0")
list=.github/test-dirs
dirs=tests
code=""
tests=false
seen=false

if [ -L "$list" ]; then
    # The gate check sees only the link's target path, never edits to that file.
    echo "tests-changed: $list is a symlink; make it a plain file" >&2
    exit 1
fi
if [ -f "$list" ]; then
    # A NUL byte makes git diff the list as binary, hiding its entries.
    if ! tr -d '\000' <"$list" | cmp -s - "$list"; then
        echo "tests-changed: $list has a NUL byte; make it plain text" >&2
        exit 1
    fi
    while IFS= read -r line || [ -n "$line" ]; do
        entry=$(printf '%s\n' "${line%%#*}" | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')
        if [ -z "$entry" ]; then
            continue
        fi
        if ! printf '%s\n' "$entry" | grep -Eq '^[A-Za-z0-9_-][A-Za-z0-9_.-]*(/[A-Za-z0-9_-][A-Za-z0-9_.-]*)*/?$'; then
            echo "tests-changed: $list: '$entry' is not a plain folder path from the repo root" >&2
            exit 1
        fi
        dirs="$dirs ${entry%/}"
    done <"$list"
fi

in_test_dir() {
    for dir in $dirs; do
        case $1 in
            "$dir"/*) return 0 ;;
        esac
    done
    return 1
}

while IFS= read -r path || [ -n "$path" ]; do
    if [ -z "$path" ]; then
        continue
    fi
    seen=true
    if in_test_dir "$path"; then
        tests=true
        continue
    fi
    case $path in
        uv.lock | */uv.lock) continue ;;
        .github/workflows/* | */.github/workflows/*) continue ;;
        .github/dependabot.yml | */.github/dependabot.yml) continue ;;
    esac
    if [ "$(printf '%s\n' "$path" | sh "$here/docs-only.sh")" = "docs_only=true" ]; then
        continue
    fi
    code="$code$path
"
done

if [ "$seen" = false ]; then
    echo "tests-changed: no changed files to check" >&2
    exit 1
fi

if [ -n "$code" ] && [ "$tests" = false ]; then
    echo "tests-changed: code changed without a change in a test folder ($(printf '%s/ ' $dirs | sed 's/ $//')):" >&2
    printf '%s' "$code" | sed 's/^/  /' >&2
    exit 1
fi
