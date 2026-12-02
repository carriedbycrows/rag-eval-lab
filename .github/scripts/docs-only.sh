#!/bin/sh
# Decide whether a change is docs-only, so CI's test job can skip its other steps.
#
# Reads changed paths, one per line, on stdin. Prints `docs_only=true` when every
# path is under docs/ or is a Markdown file at the repo root, and `docs_only=false`
# otherwise. Anything a test, build or script reads is code, and so is any
# CLAUDE.md, which every Claude session reads as instructions. An empty list is not
# docs-only, so the tests run (fail closed). The output line goes straight into
# $GITHUB_OUTPUT.

set -u

seen=false
while IFS= read -r path || [ -n "$path" ]; do
    if [ -z "$path" ]; then
        continue
    fi
    seen=true
    case $path in
        CLAUDE.md | */CLAUDE.md)
            echo "docs_only=false"
            exit 0
            ;;
        docs/*) ;;
        */*)
            echo "docs_only=false"
            exit 0
            ;;
        *.md) ;;
        *)
            echo "docs_only=false"
            exit 0
            ;;
    esac
done

if [ "$seen" = true ]; then
    echo "docs_only=true"
else
    echo "docs_only=false"
fi
