#!/bin/sh
# Fail a pull request whose added lines weaken a gate (bramblestack Engineering
# Foundation, non-negotiable 10), and list the guardrail files it changes.
#
# Reads a unified diff (git diff --no-renames) on stdin. An added line that
# skips or narrows tests, disables a rule or check, or bypasses the pre-push
# hook fails the check unless it names an ADR that exists in docs/adr/, in the
# form `exception: ADR-0007` (docs/adr/0007-*.md, from the current directory).
# Kit conventions pass: `continue-on-error: false`, `xfail_strict = true`,
# `noqa: TID251` on a line naming the acceptance criterion that defines its wait
# (`AC-n`), and a strict expected failure (xfail, expectedFailure) on a line
# naming the criterion its test waits for (v2.1.10, AC-102).
# ADR-0000 is the kit's OSV ADR, which every kitted repo has, so it counts only
# in osv-scanner.toml and .claude/hooks/warn-dates.sh (AC-101).
# A gitleaks settings file (.gitleaks.toml, .gitleaksignore, gitleaks.toml) can
# turn the secret scan off, so one with added lines fails unless one of them
# names an existing ADR (AC-103). So does .github/scripts/gitleaks-defaults.toml,
# which the scans read, for any line beyond gitleaks' own rules (useDefault).
# An added entry in a .github/test-dirs file, a folder the tests-with-code
# check counts as tests, needs a named, existing ADR the same way; blank and
# comment lines pass.
# A file git diffs as binary (a NUL byte, or a .gitattributes setting such as
# -diff) shows no lines to check, so it fails unless is_binary_asset lists its
# extension or it is deleted or exempt; an ADR can't be named inside a binary
# file, so another binary type needs that list updated on main. Paths git ends
# with a tab (a space in the path) or quotes (non-ASCII) are read too.
# Markdown files are not checked, nor this script and the kit's Bash guard,
# which name the patterns themselves; CI runs the base branch's copy of this
# script, so a pull request can't loosen the check that judges it.
# Files under .github/, .githooks/ or .claude/, any CLAUDE.md or
# .gitattributes, and the scanners' and tools' config (.semgrep*, osv-scanner.toml, pyproject.toml) are
# listed on stdout and in $GITHUB_STEP_SUMMARY when it is set, for the
# reviewer, including mode-only changes. So are checks the diff removes on
# balance: asserts and test functions in test files, and steps in workflows
# (a changed assert or a test moved to another file is not a removal). Neither
# list fails the check. An empty diff passes.

set -u

patterns='continue-on-error
if: false
if: ${{ false }}
paths-ignore
--no-verify
--deselect
pytest.mark.skip
pytest.skip(
unittest.skip
nosemgrep
gitleaks:allow
noqa
type: ignore
eslint-disable
biome-ignore
xfail_strict = false
strict=False
IgnoredVulns
--ignore=
mark.skip
@skip
mypy: ignore-errors
xfail
expectedFailure'

# JavaScript test runners' skips and focuses count only at the start of a word,
# so a Python name ending in "exit(" or a call like "audit.skip(" passes.
word_patterns='test.skip(
it.skip(
xit(
describe.skip(
test.only(
it.only(
describe.only('

newline='
'
tab=$(printf '\t')
status=0
in_hunk=false
file=""
deleted=false
fkind=none
guardrails=""
removed_assert=0
removed_test=0
removed_step=0
where_assert=""
where_test=""
where_step=""

flag() {
    printf 'gate-changes: %s: %s\n' "$1" "$2" >&2
    status=1
}

is_guardrail() {
    case $1 in
        .github/* | */.github/* | .githooks/* | */.githooks/* | .claude/* | */.claude/*) return 0 ;;
        CLAUDE.md | */CLAUDE.md | .gitattributes | */.gitattributes) return 0 ;;
        .semgrep* | */.semgrep* | osv-scanner.toml | */osv-scanner.toml | pyproject.toml | */pyproject.toml) return 0 ;;
    esac
    is_gitleaks_settings "$1"
}

is_gitleaks_settings() {
    case $1 in
        .gitleaks.toml | */.gitleaks.toml | .gitleaksignore | */.gitleaksignore | gitleaks.toml | */gitleaks.toml) return 0 ;;
        .github/scripts/gitleaks-defaults.toml | */.github/scripts/gitleaks-defaults.toml) return 0 ;;
    esac
    return 1
}

# The scans' own settings file may hold gitleaks' rules and nothing else: a
# comment, a blank line, [extend] or useDefault = true needs no ADR.
is_default_line() {
    case $file in
        */gitleaks-defaults.toml | gitleaks-defaults.toml) ;;
        *) return 1 ;;
    esac
    printf '%s\n' "$1" | grep -Eq '^[[:space:]]*(#.*|\[extend\][[:space:]]*|useDefault[[:space:]]*=[[:space:]]*true[[:space:]]*)?$'
}

# Where the kit's OSV ADR (ADR-0000) may be named.
is_osv_exception_file() {
    case $file in
        osv-scanner.toml | */osv-scanner.toml) return 0 ;;
        .claude/hooks/warn-dates.sh | */.claude/hooks/warn-dates.sh) return 0 ;;
    esac
    return 1
}

# A gitleaks settings file with added lines, none naming an existing ADR, fails
# once its diff ends.
gitleaks_file=""
gitleaks_added=false
gitleaks_adr=false
finish_gitleaks() {
    if [ -n "$gitleaks_file" ] && [ "$gitleaks_added" = true ] && [ "$gitleaks_adr" = false ]; then
        flag "$gitleaks_file" "a gitleaks settings file can turn the secret scan off, so it needs an ADR named in it"
    fi
    gitleaks_file=""
    gitleaks_added=false
    gitleaks_adr=false
}

# Binary by nature, so a binary diff of it hides nothing the patterns look for.
is_binary_asset() {
    case $(printf '%s' "$1" | tr 'A-Z' 'a-z') in
        *.png | *.jpg | *.jpeg | *.gif | *.webp | *.avif | *.ico | *.bmp) return 0 ;;
        *.woff | *.woff2 | *.ttf | *.otf | *.eot | *.pdf | *.zip | *.gz) return 0 ;;
        *.mp3 | *.mp4 | *.webm | *.wav | *.ogg | *.mov | *.m4a | *.flac) return 0 ;;
        *.docx | *.xlsx | *.pptx | *.odt | *.ods | *.odp | *.tif | *.tiff | *.svgz) return 0 ;;
        *.tar | *.tgz | *.xz | *.bz2 | *.7z | *.wasm | *.sqlite | *.db) return 0 ;;
    esac
    return 1
}

is_exempt() {
    case $1 in
        *.md | /dev/null) return 0 ;;
        .github/scripts/gate-changes.sh | */.github/scripts/gate-changes.sh) return 0 ;;
        .claude/hooks/guard-bash.sh | */.claude/hooks/guard-bash.sh) return 0 ;;
    esac
    return 1
}

is_convention() {
    case $1 in
        *"continue-on-error: false"* | *"xfail_strict = true"*) return 0 ;;
    esac
    case $matched in
        xfail | expectedFailure)
            # A test written first waits for its criterion (references/ci.md),
            # strict and run: the call form, run=False or a non-strict one never
            # counts, however its strict= is spaced.
            if printf '%s\n' "$1" | grep -Eq 'pytest\.xfail\(|run *= *False|strict *= *False'; then
                return 1
            fi
            printf '%s\n' "$1" | grep -Eq 'AC-[0-9]+'
            return
            ;;
    esac
    printf '%s\n' "$1" | grep -Eq 'noqa: TID251[^#]*AC-[0-9]+'
}

has_adr() {
    adr=$(printf '%s\n' "$1" | sed -n 's/.*exception: ADR-\([0-9][0-9]*\).*/\1/p')
    if [ -z "$adr" ]; then
        return 1
    fi
    if [ "$adr" = 0000 ] && ! is_osv_exception_file; then
        flag "$file" "ADR-0000 is the kit's OSV ADR and counts only in osv-scanner.toml and .claude/hooks/warn-dates.sh: $1"
        return 0
    fi
    for found in docs/adr/"$adr"-*.md; do
        if [ -f "$found" ]; then
            return 0
        fi
    done
    flag "$file" "names ADR-$adr, which docs/adr/ doesn't have: $1"
    return 0
}

check_line() {
    matched=""
    set -f
    old_ifs=$IFS
    IFS=$newline
    for pattern in $patterns; do
        case $1 in
            *"$pattern"*)
                matched=$pattern
                break
                ;;
        esac
    done
    if [ -z "$matched" ]; then
        for pattern in $word_patterns; do
            case " $1" in
                *[![:alnum:]_]"$pattern"*)
                    matched=$pattern
                    break
                    ;;
            esac
        done
    fi
    IFS=$old_ifs
    set +f
    if [ -z "$matched" ]; then
        # Ruff honours its silencing comment in any letter case (NOQA, NoQA).
        case $1 in
            *[Nn][Oo][Qq][Aa]*) matched=noqa ;;
        esac
    fi
    if [ -z "$matched" ] || is_convention "$1" || has_adr "$1"; then
        return
    fi
    flag "$file" "'$matched' weakens a gate: $1"
}

# An added test-dirs entry makes code under that folder count as tests.
check_test_dir() {
    case $file in
        .github/test-dirs | */.github/test-dirs) ;;
        *) return ;;
    esac
    entry=${1%%#*}
    case $entry in
        *[![:space:]]*) ;;
        *) return ;;
    esac
    if has_adr "$1"; then
        return
    fi
    flag "$file" "a new test folder counts its code as tests, so it needs an ADR: $1"
}

# Whether the current file can hold checks to count: workflow, test or none.
file_kind() {
    case $file in
        .github/workflows/* | */.github/workflows/*) fkind=workflow ;;
        tests/* | */tests/* | test_*.py | */test_*.py | *_test.py | *.test.[jt]s | *.spec.[jt]s) fkind=test ;;
        *) fkind=none ;;
    esac
}

# Count a check line: +1 for a removal, -1 for an addition. It runs once per
# changed line of a test or workflow file, so it starts no subshell.
count() {
    text=$2
    text=${text#"${text%%[![:space:]]*}"}
    kind=""
    if [ "$fkind" = workflow ]; then
        case $text in
            "- "[a-z]*:*) kind=step ;;
        esac
    else
        case $text in
            "def test_"* | "async def test_"* | "test('"* | 'test("'* | 'test(`'* | "it('"* | 'it("'* | 'it(`'*) kind=test ;;
            "assert "* | "assert("* | "self.assert"* | "expect("*) kind=assert ;;
        esac
    fi
    case $kind in
        assert)
            removed_assert=$((removed_assert + $1))
            if [ "$1" -gt 0 ]; then where_assert="$where_assert$file$newline"; fi
            ;;
        test)
            removed_test=$((removed_test + $1))
            if [ "$1" -gt 0 ]; then where_test="$where_test$file$newline"; fi
            ;;
        step)
            removed_step=$((removed_step + $1))
            if [ "$1" -gt 0 ]; then where_step="$where_step$file$newline"; fi
            ;;
    esac
}

removals() {
    if [ "$2" -gt 0 ]; then
        printf '  %s %s (%s)\n' "$2" "$1" "$(printf '%s' "$3" | sort -u | tr '\n' ' ' | sed 's/ $//')"
    fi
}

while IFS= read -r line || [ -n "$line" ]; do
    case $line in
        'diff --git '*)
            finish_gitleaks
            in_hunk=false
            deleted=false
            case $line in
                *' "b/'*)
                    file=${line##* \"b/}
                    file=${file%\"}
                    ;;
                *)
                    # With --no-renames both halves are one path P: "a/P b/P".
                    # Split at the " b/" whose two sides match, so P may hold one.
                    rest=${line#diff --git a/}
                    head=${rest%% b/*}
                    file=${rest#* b/}
                    while [ "$head" != "$file" ]; do
                        case $file in
                            *' b/'*) ;;
                            *) break ;;
                        esac
                        head="$head b/${file%% b/*}"
                        file=${file#* b/}
                    done
                    ;;
            esac
            file_kind
            if is_guardrail "$file"; then
                guardrails="$guardrails$file$newline"
            fi
            if is_gitleaks_settings "$file"; then
                gitleaks_file=$file
            fi
            continue
            ;;
    esac
    if [ "$in_hunk" = false ]; then
        # A deleted file keeps the path from its diff --git line, so its
        # removed checks are counted against it.
        case $line in
            '+++ b/'*)
                file=${line#+++ b/}
                file=${file%"$tab"}
                file_kind
                ;;
            '@@'*) in_hunk=true ;;
            'deleted file mode '*) deleted=true ;;
            'Binary files '*)
                if [ "$deleted" = false ] && ! is_binary_asset "$file" && ! is_exempt "$file"; then
                    flag "$file" "diffed as binary, so its added lines can't be checked; remove the NUL byte or the .gitattributes setting (a real binary type needs is_binary_asset updated on main)"
                fi
                ;;
        esac
        continue
    fi
    case $line in
        '+'*)
            if ! is_exempt "$file"; then
                check_line "${line#+}"
                check_test_dir "${line#+}"
                if [ "$fkind" != none ]; then count -1 "${line#+}"; fi
            fi
            if [ -n "$gitleaks_file" ] && ! is_default_line "${line#+}"; then
                gitleaks_added=true
                if has_adr "${line#+}"; then gitleaks_adr=true; fi
            fi
            ;;
        '-'*)
            if [ "$fkind" != none ]; then count 1 "${line#-}"; fi
            ;;
    esac
done
finish_gitleaks

if [ -n "$guardrails" ]; then
    list=$(printf '%s' "$guardrails" | sort -u)
    echo "gate-changes: guardrail files changed; the reviewer checks each for a weakened gate:"
    printf '%s\n' "$list" | sed 's/^/  /'
    if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
        {
            echo "### Guardrail files changed"
            echo '```text'
            printf '%s\n' "$list" | sed 's/`/'"'"'/g'
            echo '```'
        } >>"$GITHUB_STEP_SUMMARY"
    fi
fi

removed=$(
    removals "asserts removed" "$removed_assert" "$where_assert"
    removals "test functions removed" "$removed_test" "$where_test"
    removals "CI steps removed" "$removed_step" "$where_step"
)
if [ -n "$removed" ]; then
    echo "gate-changes: this pull request removes checks; the reviewer confirms each removal is intended:"
    printf '%s\n' "$removed"
    if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
        {
            echo "### Checks removed"
            echo '```text'
            printf '%s\n' "$removed" | sed 's/`/'"'"'/g'
            echo '```'
        } >>"$GITHUB_STEP_SUMMARY"
    fi
fi

if [ "$status" -ne 0 ]; then
    echo "gate-changes: a pull request may not weaken a gate (non-negotiable 10). A real exception is recorded in an ADR in docs/adr/, approved as the foundation's Who approves what says, and the line names it: exception: ADR-NNNN" >&2
fi

exit "$status"
