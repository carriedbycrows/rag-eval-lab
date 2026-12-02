#!/bin/sh
# Check vendored skills, which the foundation treats as dependencies.
#
# A skill folder is a folder that holds a SKILL.md. Each one needs a PROVENANCE.md
# with `source:`, `commit:` (7 to 40 hex characters) and `modified: yes|no` lines.
# Every other file must be text, and none may contain the words curl or wget, or
# WebFetch, `npx -y`, `npx --yes` or `@latest` (in any case); no SKILL.md may
# contain a URL. Symlinks are not allowed. Skills never fetch instructions at
# run time. A file that can't be read fails the check.
#
# Usage: scripts/check-skills.sh [folder...]
# With no folders, checks .claude/skills/ and, where it exists, kit/, from the
# repo root.

set -u

if [ "$#" -eq 0 ]; then
    for root in .claude/skills kit; do
        if [ -d "$root" ]; then
            set -- "$@" "$root"
        fi
    done
    if [ "$#" -eq 0 ]; then
        echo "no skill folders: found neither .claude/skills nor kit; run from the repo root" >&2
        exit 1
    fi
fi

status=0

fail() {
    printf '%s\n' "$*" >&2
    status=1
}

# grep exits 0 on a match, 1 on none and 2 or more on an error.
scan() {
    message=$1
    shift
    hits=$(grep "$@")
    case $? in
        0)
            fail "$hits"
            fail "$message"
            ;;
        1) ;;
        *) fail "$file: could not be read" ;;
    esac
}

for root in "$@"; do
    if [ ! -d "$root" ]; then
        fail "$root: no such folder"
    fi
done

if ! links=$(find "$@" -type l); then
    fail "could not list $*"
fi
if [ -n "$links" ]; then
    fail "$links"
    fail "symlinks are not allowed in skill folders; copy the files in"
fi

if ! skills=$(find "$@" -type f -name SKILL.md); then
    fail "could not list $*"
fi
if [ -z "$skills" ]; then
    printf 'no skills found in %s\n' "$*"
    exit "$status"
fi

set -f
newline='
'
old_ifs=$IFS
IFS=$newline
for skill_md in $(printf '%s\n' "$skills" | sort); do
    dir=$(dirname "$skill_md")
    printf 'checking %s\n' "$dir"

    provenance=$dir/PROVENANCE.md
    if [ ! -f "$provenance" ]; then
        fail "$dir: missing PROVENANCE.md"
    else
        grep -q '^source: [^ ]' "$provenance" ||
            fail "$provenance: needs a 'source:' line"
        grep -Eq '^commit: [0-9a-f]{7,40}$' "$provenance" ||
            fail "$provenance: needs a 'commit:' line of 7 to 40 hex characters"
        grep -Eq '^modified: (yes|no)$' "$provenance" ||
            fail "$provenance: needs a 'modified: yes' or 'modified: no' line"
    fi

    if ! files=$(find "$dir" -type f ! -path "$provenance"); then
        fail "$dir: could not list its files"
    fi
    for file in $files; do
        if [ -s "$file" ] && ! grep -qI '' "$file"; then
            fail "$file: binary files are not allowed in skill folders"
            continue
        fi
        scan "$file: skills must not fetch with curl or wget" -Hniw -E 'curl|wget' "$file"
        scan "$file: skills must not use WebFetch, npx -y or @latest" \
            -HniF -e 'WebFetch' -e 'npx -y' -e 'npx --yes' -e '@latest' "$file"
    done

    file=$skill_md
    scan "$skill_md: a SKILL.md must not point at URLs; copy what it needs into the skill folder" \
        -HniE 'https?://' "$skill_md"
done
IFS=$old_ifs

exit "$status"
