#!/bin/sh
# Claude Code PreToolUse hook for the Bash tool (bramblestack Engineering
# Foundation, non-negotiables 3, 4 and 10).
#
# Claude Code passes a JSON object on stdin; the command is in it as a string.
# Matching is in lower case, with no JSON parser. Exit 2 blocks the call and
# shows stderr to Claude.
#
# Ways around the pre-push hook (AC-16) are matched on the whole payload, so a
# tool description that names them is blocked too, and Claude then rewords it:
# --no-verify and its abbreviations down to --no-veri (git accepts unambiguous
# ones), unsetting core.hooksPath or setting it to anything but .githooks (git
# config keys ignore case), and chmod on .githooks other than making it
# executable.
#
# The rest is matched on the command alone, because the payload also carries
# the session's paths and the call's description (v2.0.4):
# - AC-18: writing, moving or deleting files in .github/, .githooks/ or
#   .claude/ (the Edit tool changes those), also by download, unpacking, git
#   checkout or restore, or a recursive copy (v2.1.10, AC-105);
# - AC-19: deploys and remote database or storage commands (they go through
#   CI), also through a package script or make target (AC-106);
# - AC-20: printing a .env or .env.* file, also by a recursive search (AC-104).
# - AC-27: merging a pull request (gh pr merge, --admin, a gh api merge
#   endpoint, a GitHub MCP merge tool, which the kit's settings also send here).
#   Merging is Oskar's.
# These are pattern matches. The guard catches drift and mistakes by a
# cooperating session, not a determined adversary: a bypass that needs a
# deliberately built command (a Python one-liner, git apply, a shell alias) is
# a known gap to list in the ADRs, not a review FAIL; one a session could hit
# by accident still fails. CI's gate-change check still runs.

set -u

payload=$(tr 'A-Z' 'a-z')

# The command's JSON string, escapes kept. If it can't be found, the whole
# payload is judged, which can only block more.
command=$(printf '%s' "$payload" | sed -E 's/.*"command" *: *"(([^"\\]|\\.)*)".*/\1/')
# A line break arrives escaped (\n); make it a separator, so a command that
# starts a new line is judged like one after ";" (a \r before it, from a Windows
# line ending, is left as it is). A tab (\t) is a space to the shell. A backslash
# the user typed arrives as \\: it becomes a control character first (JSON never
# carries a raw one), so a typed "\n" stays text, and a backslash before a line
# break, which continues the line, becomes a space. The shell continues a line
# only before \n; joining \r\n too blocks more, but can let an exemption on the
# first line (--dry-run, --local, chmod +x) cover the second (ADR 0004).
bs=$(printf '\001')
command=$(printf '%s' "$command" | sed -e "s/\\\\\\\\/$bs/g" -e "s/$bs\\\\r\\\\n/ /g" -e "s/$bs\\\\n/ /g" -e 's/\\t/ /g' -e 's/\\n/; /g')

block() {
    echo "guard-bash: $1; the pre-push hook must run on every push. A real need is an exception under the foundation's first rule, not a bypass." >&2
    exit 2
}

deny() {
    echo "guard-bash: $1 A real need is an exception under the foundation's first rule, not a bypass." >&2
    exit 2
}

matches() {
    printf '%s' "$command" | grep -Eq -- "$1"
}

# AC-27: merging is Oskar's. The kit's settings send GitHub MCP merge tools here
# as well as Bash commands. An MCP tool is judged by its name alone: one that
# merges a pull request or a branch is blocked, any other passes.
merge_is_oskars="merging is Oskar's, also when he asks a session to do it: open the pull request, mark it ready and leave the merge to him. A gh call with an option before its command is blocked too; put the command first."
tool=$(printf '%s' "$payload" | sed -n -E 's/.*"tool_name" *: *"([^"]*)".*/\1/p')
case $tool in
    mcp__*)
        if printf '%s' "$tool" | grep -Eq '(^|_)merge(_.*)?_(pull|pr|branch)(_|$)|(^|_)(pull|pr|branch)_(.*_)?merge(_|$)|auto_?merge'; then
            deny "$merge_is_oskars"
        fi
        exit 0
        ;;
esac

case $payload in
    *--no-veri*) block "--no-verify skips the pre-push hook" ;;
esac

case $payload in
    *core.hookspath*)
        if printf '%s' "$payload" | grep -Eq -- '--unset[^";&|]*core\.hookspath'; then
            block "unsetting core.hooksPath turns the pre-push hook off"
        fi
        if printf '%s' "$payload" | grep -Eo 'core\.hookspath[ =]+[^ ";&|)]*' | grep -Evq '^core\.hookspath[ =]+\.githooks$'; then
            block "core.hooksPath must stay .githooks"
        fi
        ;;
esac

case $payload in
    *chmod*.githooks*)
        if printf '%s' "$payload" | grep -Eo 'chmod [^";&|]*\.githooks' | grep -Evq '^chmod ([augo]*\+x|0?755) '; then
            block "the pre-push hook must stay executable"
        fi
        ;;
esac

# AC-18: guardrail files change through the Edit tool, never the shell.
guarded='\.(github|githooks|claude)([^a-z0-9_.-]|$)'
writers='(^|[^a-z0-9_.-])(rm|rmdir|unlink|mv|ln|truncate|shred|tee|touch) '
copiers='(^|[^a-z0-9_.-])(cp|rsync|install) [^;&|]*'
edit_tool="shell writes to .github/, .githooks/ or .claude/ are blocked; change CI, hook and config files with the Edit tool."
# Every word of a copy that could be a destination: all but its first source,
# options and any comment included (-t.github, --target=.claude). Copying out
# of a guardrail folder names it first; copying two guardrail files out in one
# command is blocked too, and the session copies them one at a time. A mode
# (install -m 644) is not a source. When cp or install has a target option
# (-t, -rt, --target; -T reads the same once lower-cased), no word is a source.
copy_words() {
    awk '{
        cmd = $1; sub(/^[^a-z]*/, "", cmd)
        target = 0
        if (cmd != "rsync")
            for (i = 2; i <= NF; i++)
                if ($i ~ /^-[a-z]*t$/ || $i ~ /^--t[a-z-]*$/) target = 1
        src = 0
        for (i = 2; i <= NF; i++) {
            t = $i
            if (!target && !src && t !~ /^-/ && t !~ /^[0-9]*[<>&]/ && t !~ /^[0-7][0-7][0-7][0-7]?$/) { src = 1; continue }
            print t
        }
    }'
}
# A recursive copy writes into a guardrail folder when a source is one (copied
# into the repo, not to an absolute path such as /tmp), or when it pours a
# folder's contents (src/. for cp, src/ for rsync) into the repo root (AC-105).
# Prints each such copy.
recursive_copies() {
    awk '{
        cmd = $1; sub(/^[^a-z]*/, "", cmd)
        rec = (cmd == "rsync"); n = 0
        for (i = 2; i <= NF; i++) {
            t = $i; gsub(/["\047\\]/, "", t)
            if (t ~ /^#/ || t ~ /^[0-9]*[<>&]/) break
            if (t ~ /^-/) {
                if (cmd != "rsync" && (t ~ /^-[a-z]*[ra]/ || t == "--recursive" || t == "--archive")) rec = 1
                if (cmd == "rsync" && (t == "-e" || t == "-f" || t == "--exclude" || t == "--include" || t == "--filter")) i++
                continue
            }
            w[++n] = t
        }
        if (!rec || n < 2) next
        dest = w[n]
        if (dest ~ /^(\/|~)/) next
        for (k = 1; k < n; k++) {
            if (w[k] ~ /(^|\/)\.(github|githooks|claude)\/?$/) { print; next }
            if (dest ~ /^\.\/?$/ && w[k] ~ /\/\.?$/) { print; next }
        }
    }'
}
# Where a download, an unpacked archive or dd puts its file: curl -o/--output/
# --output-dir, wget -O/-o/-P and their long forms, tar -C/--directory, unzip
# -d, dd of= (lower case here, so -O reads as -o and -C as -c).
output_to="((^|[^a-z0-9_.-])curl [^;&|]*(-[a-z]*o|--output(-dir)?)|(^|[^a-z0-9_.-])wget [^;&|]*(-[a-z]*[op]|--output-(document|file)|--directory-prefix)|(^|[^a-z0-9_.-])tar [^;&|]*(-[a-z]*c|--directory)|(^|[^a-z0-9_.-])unzip [^;&|]*-[a-z]*d)( +|=)[\"'\\\\]*[^ ;&|]*${guarded}"
# A file read through "<" is not written, so input redirects are left out here.
written=$(printf '%s' "$command" | sed -E 's/<+ *[^ ;&|<>]*//g')
if printf '%s' "$written" | grep -Eq -- "${writers}[^;&|]*${guarded}" \
    || printf '%s' "$written" | grep -Eo -- "$copiers" | copy_words | grep -Eq -- "$guarded" \
    || matches ">>?[|&]? *[^ ;&|<>]*${guarded}" \
    || matches "(^|[^a-z0-9_.-])g?sed [^;&|]*(-[a-z0-9]*i|--in-place)[^;&|]*${guarded}" \
    || matches "(^|[^a-z0-9_.-])perl [^;&|]*-[a-z0-9]*i[^;&|]*${guarded}" \
    || matches "(^|[^a-z0-9_.-])find [^;&|]*${guarded}[^;&|]*(-delete|-exec(dir)? +([^ ;&|]*/)?(rm|rmdir|unlink|mv|cp|ln|truncate|shred|tee|sed|gsed|perl|chmod) )" \
    || matches "$output_to" \
    || matches "(^|[^a-z0-9_.-])dd [^;&|]*of=[\"'\\\\]*[^ ;&|]*${guarded}" \
    || matches "(^|[^a-z0-9_.-])git +(checkout|restore) [^;&|]*${guarded}" \
    || [ -n "$(printf '%s' "$written" | grep -Eo -- "$copiers" | recursive_copies)" ]; then
    deny "$edit_tool"
fi
if printf '%s' "$command" | grep -Eo "chmod [^;&|]*${guarded}" | grep -Evq '^chmod ([augo]*\+x|0?755) '; then
    deny "$edit_tool"
fi

# AC-19: production changes go through CI, and live data is never read from a
# session (Oskar, 25 Oct 2026). Wrangler, Supabase and Forge calls are judged
# against an allow list (Oskar, 25 Oct 2026), so a command a later release adds
# is blocked until it is listed. A call passes when it is local (--local, or a
# local-only command below), creates a new, empty resource, or asks only for
# help or the version; flags that reach live resources (--remote, -r, remote
# bindings, --linked, --db-url, --from-dash) always block, and `wrangler deploy`
# passes only with --dry-run. The command must come straight after the tool's
# name: an option there (--env dev deploy) blocks, since its value would read as
# the command. Quoted text is ignored, a comment ends the call, and $( ), ( )
# and backticks end it too, so a call nested in another is judged on its own.
through_ci="deploys and remote database or storage commands are blocked; production changes go through CI. Use local commands here (wrangler dev, --local); a harmless command that is blocked needs adding to the guard's allow list."
wrangler_allow='dev|types|init|login|logout|whoami|docs|generate|d1 create|d1 migrations create|kv namespace create|kv:namespace create|r2 bucket create|queues create|vectorize create|hyperdrive create|pages project create|pages dev'
supabase_allow='start|stop|status|init|link|unlink|login|logout|help|completion|db reset|db diff|db lint|db start|migration new|migration up|migration squash|functions new|functions serve|gen signing-key|test db|test new|projects create|branches create'
forge_allow='tunnel|lint|create|register|login|logout|whoami|settings|autocomplete'
# Each call of a tool on its own line; a version may follow the name (wrangler@3).
# The text judged is the command, or $2 when given.
calls() {
    printf '%s' "${2-$command}" | grep -Eo -- "(^|[^a-z0-9_.-])$1(@[^ ;&|()\`]*)? [^;&|()\`]*"
}
# Prints every call (on stdin) that the allow list ($1) doesn't cover.
not_allowed() {
    awk -v allow="$1" '
    NF == 0 { next }
    {
        line = ""; q = ""
        for (i = 1; i <= length($0); i++) {
            c = substr($0, i, 1)
            if (q != "") { if (c == q) q = ""; continue }
            if (c == "\"" || c == "\047") { q = c; continue }
            line = line c
        }
        n = split(line, w, " ")
        path = ""; is_local = 0; remote = 0; dry = 0; help = 0; first_opt = 0
        for (i = 2; i <= n; i++) {
            if (w[i] ~ /^#/) break
            if (w[i] == "--local") is_local = 1
            if (w[i] == "-r" || w[i] ~ /^--(remote|linked|db-url|from-dash|x-remote|experimental-remote)/) remote = 1
            if (w[i] == "--dry-run") dry = 1
            if (w[i] == "--help" || w[i] == "-h" || w[i] == "--version") help = 1
            if (w[i] ~ /^-/) { if (path == "") first_opt = 1; continue }
            path = path " " w[i]
        }
        if (remote) { print; next }
        if (first_opt && path != "" && !help) { print; next }
        if (is_local || help || path == "") next
        if (dry && path ~ /^ deploy( |$)/) next
        if ((path " ") ~ ("^ (" allow ") ")) next
        print
    }'
}
if [ -n "$(calls wrangler | not_allowed "$wrangler_allow")$(calls supabase | not_allowed "$supabase_allow")$(calls forge | not_allowed "$forge_allow")" ]; then
    deny "$through_ci"
fi

# AC-106: a deploy through a package script or a make target is a deploy too.
# A script or target named deploy, release or publish (deploy:prod, release-x)
# blocks, as does a package manager's own publish; dev, build and test pass.
# Package managers: the word after run or run-script, else the first word that
# isn't an option. Make: every target, skipping the options that take a value.
deploy_name='^(deploy|release|publish)([:_-].*)?$'
package_deploys() {
    awk -v name="$deploy_name" '
    NF == 0 { next }
    {
        n = 0
        for (i = 2; i <= NF; i++) { t = $i; gsub(/["\047\\]/, "", t); if (t ~ /^#/) break; w[++n] = t }
        first = ""; after_run = ""; saw_run = 0; prev = ""
        for (i = 1; i <= n; i++) {
            if (w[i] ~ /^-/) continue
            if (saw_run) { after_run = w[i]; break }
            if (w[i] == "run" || w[i] == "run-script") { saw_run = 1; continue }
            if (first == "") first = w[i]
            else if (first == "npm" && w[i] == "publish") { print; next }
            else break
        }
        if (saw_run) { if (after_run ~ name) print; next }
        if (first ~ name) print
    }'
}
make_deploys() {
    awk -v name="$deploy_name" '
    NF == 0 { next }
    {
        for (i = 2; i <= NF; i++) {
            t = $i; gsub(/["\047\\]/, "", t)
            if (t ~ /^#/) break
            if (t ~ /^-[cfiow]$/ || t ~ /^--(directory|file|makefile|include-dir|old-file|what-if)$/) { i++; continue }
            if (t ~ /^-/ || t ~ /=/) continue
            if (t ~ name) { print; next }
        }
    }'
}
if [ -n "$(calls npm | package_deploys)$(calls pnpm | package_deploys)$(calls yarn | package_deploys)$(calls bun | package_deploys)$(calls make | make_deploys)" ]; then
    deny "$through_ci"
fi

# AC-20: secrets never reach the chat.
# The argument before .env ends in a character a file name can't continue with.
env_file='([^;&|]*[^a-z0-9_.-])?\.env(\.[a-z0-9_-]+)*([^a-z0-9_.-]|$)'
readers='(^|[^a-z0-9_.-])(cat|tac|less|more|head|tail|bat|nl|od|xxd|hexdump|strings|grep|egrep|fgrep|rg|ag|awk|gawk|sed|cut|sort|uniq|diff|base64|jq|source|view|vi|vim|nano) '
# A search told to skip .env files names them without reading them (AC-104):
# grep --exclude=.env*, rg -g '!.env*'.
skips_env='(--exclude[= ]|(-g|--i?glob)[= ]*)["'"'"'\\]*!?\.env\*["'"'"'\\]*'
unread=$(printf '%s' "$command" | sed -E "s/${skips_env}//g")
if printf '%s' "$unread" | grep -Eq -- "${readers}${env_file}" \
    || printf '%s' "$unread" | grep -Eq -- "(^|[^a-z0-9_./~-])\. +${env_file}"; then
    deny "printing a .env file would put its secrets in the chat. Copy .env.example with cp, or let the app load .env itself."
fi

# AC-104: a recursive search reads .env files too: grep, egrep or fgrep with
# -r, -R (read as -r here), --recursive, --dereference-recursive or -d recurse;
# rg with --hidden, -. , -uu or --no-ignore (plain rg skips hidden and ignored
# files). It passes when it excludes .env* (the forms above); git grep searches
# only tracked files and passes.
recursive_searches() {
    awk '
    NF == 0 { next }
    {
        cmd = $1; sub(/^[^a-z]*/, "", cmd)
        n = 0
        for (i = 2; i <= NF; i++) { t = $i; gsub(/["\047\\]/, "", t); if (t ~ /^#/) break; w[++n] = t }
        reads = 0; skips = 0; includes = 0; unsafe = 0
        for (i = 1; i <= n; i++) {
            t = w[i]
            if (cmd == "rg") {
                if (t == "--hidden" || t ~ /^--no-ignore/ || t ~ /^-[a-z]*\./ || t ~ /^-[a-z]*uu/) reads = 1
                if (t ~ /^(-g|--glob=|--iglob=|-g=)!\.env\*$/ || ((t == "-g" || t == "--glob" || t == "--iglob") && w[i + 1] == "!.env*")) skips = 1
            } else {
                if (t ~ /^-[a-z]*r[a-z]*$/ || t == "--recursive" || t == "--dereference-recursive" || t == "--directories=recurse" || ((t == "-d" || t == "--directories") && w[i + 1] == "recurse")) reads = 1
                if (t == "--exclude=.env*" || (t == "--exclude" && w[i + 1] == ".env*")) skips = 1
                # Kept to source files: every --include is *.<a code extension>.
                # Any other glob (*, *.*, .*, *.local) can match .env or .env.local.
                if (t ~ /^--include=/) {
                    includes++
                    if (substr(t, 11) !~ /^\*\.(py|pyi|js|jsx|mjs|cjs|ts|tsx|vue|svelte|go|rs|rb|java|kt|swift|c|h|cpp|hpp|cs|php|sh|sql|md|html|css|scss|toml|yml|yaml|json)$/) unsafe = 1
                }
            }
        }
        if (includes && !unsafe) skips = 1
        if (reads && !skips) print
    }'
}
searched=$(printf '%s' "$command" | sed -E 's/(^|[^a-z0-9_.-])git +grep / git-grep /g')
if [ -n "$(calls grep "$searched" | recursive_searches)$(calls egrep "$searched" | recursive_searches)$(calls fgrep "$searched" | recursive_searches)$(calls rg "$searched" | recursive_searches)" ]; then
    deny "a recursive search can read .env files and put their secrets in the chat. Use the Grep tool or git grep, or exclude them: grep -r --exclude='.env*', rg -g '!.env*'."
fi

# AC-27: merging is Oskar's. Each gh call is judged by its command words, quoted
# text left out: `pr merge`, and --admin anywhere. An option before the command
# (gh -R o/r pr merge, gh pr -R o/r merge) would hide it, so that blocks too,
# except for help and the version. A gh api call is judged on its whole text,
# quoted or not: a merge endpoint (/merge, /merges, auto_merge) or a merging
# GraphQL mutation blocks, which also stops a harmless read of /merge.
gh_merges() {
    awk '
    NF == 0 { next }
    {
        line = ""; q = ""
        for (i = 1; i <= length($0); i++) {
            c = substr($0, i, 1)
            if (q != "") { if (c == q) q = ""; continue }
            if (c == "\"" || c == "\047") { q = c; continue }
            line = line c
        }
        n = split(line, w, " ")
        if (w[2] ~ /^-/) {
            if (w[2] == "--help" || w[2] == "-h" || w[2] == "--version") next
            print; next
        }
        if (w[2] == "pr" && (w[3] == "--help" || w[3] == "-h")) next
        if (w[2] == "pr" && (w[3] ~ /^-/ || w[3] == "merge")) { print; next }
        for (i = 2; i <= n; i++)
            if (w[i] == "--admin" || w[i] ~ /^--admin=/) { print; next }
    }'
}
if [ -n "$(calls gh | gh_merges)" ] \
    || matches '(^|[^a-z0-9_.-])gh +api [^;&|]*(/merges?([^a-z0-9_/-]|$)|auto_?merge|mergepullrequest|mergebranch)'; then
    deny "$merge_is_oskars"
fi

exit 0
