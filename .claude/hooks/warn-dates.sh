#!/bin/sh
# Claude Code SessionStart hook (bramblestack Engineering Foundation, v2.1.3,
# AC-21, AC-22, AC-25, AC-72 and AC-74).
#
# An OSV-Scanner exception ends on its ignoreUntil date, and from that day every
# push and CI run is red. This reads osv-scanner.toml in the project folder and
# prints, for the session to pass on to Oskar, each exception that ends within
# 14 days or has ended. Claude Code adds what a SessionStart hook prints to the
# session's context.
#
# It only reads that one file: no network, no file changed, and it always exits
# 0, so it can never stop a session from starting. It says nothing when no date
# is near. An exception whose date it can't read gets one line, never silence.
#
# It reads the file by lines, with no TOML parser: a table header, then `id`
# and `ignoreUntil` each on a line of their own, as OSV-Scanner's own examples
# and every repo's file are written. An exception written another way (inline,
# lower case, spaces in the header) gets the "can't read" line. Dates are UTC,
# and the day itself counts as ended.
#
# Usage: warn-dates.sh [YYYY-MM-DD]   the date is "today", for the tests.

file="${CLAUDE_PROJECT_DIR:-.}/osv-scanner.toml"
window=14

[ -e "$file" ] || exit 0
if [ ! -f "$file" ] || [ ! -r "$file" ]; then
    echo "bramblestack date check: can't read osv-scanner.toml, so an exception may end unnoticed. Tell Oskar in your first reply."
    exit 0
fi

today=${1:-$(date -u +%Y-%m-%d)}

awk -v today="$today" -v window="$window" '
function day_number(text,    y, m, d) {
    if (text !~ /^[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]/) return -1
    y = substr(text, 1, 4) + 0; m = substr(text, 6, 2) + 0; d = substr(text, 9, 2) + 0
    if (m < 1 || m > 12 || d < 1 || d > 31) return -1
    if (m <= 2) { y--; m += 12 }
    return 365 * y + int(y / 4) - int(y / 100) + int(y / 400) + int((153 * (m - 3) + 2) / 5) + d
}
function value(line) {
    sub(/^[^=]*=[ \t]*/, "", line)
    sub(/[ \t]*(#.*)?$/, "", line)
    return line
}
function close_entry(    ends, left) {
    if (!inside) return
    inside = 0
    if (id == "") id = "an exception without an id"
    ends = day_number(until)
    if (ends < 0) {
        unread = unread (unread == "" ? "" : ", ") id
        return
    }
    left = ends - now
    if (left > window) return
    due++
    if (left <= 0) {
        expired++
        lines = lines "- " id " ended " substr(until, 1, 10) ": expired\n"
    } else {
        lines = lines "- " id " ends " substr(until, 1, 10) ": " left (left == 1 ? " day" : " days") " left\n"
    }
}
BEGIN { now = day_number(today) }
{ sub(/^[ \t]+/, "") }
/^#/ { next }
/^\[/ {
    close_entry()
    # A header that names the table another way (spaces, lower case).
    if ($0 !~ /^\[\[IgnoredVulns\]\]/ && tolower($0) ~ /ignoredvulns/) stray = 1 # exception: ADR-0000
    # The next line reads the name of the table and adds no exception. The
    # gate-change check in CI cannot tell, so it names the ADR that records this.
    # (No apostrophes in here: this program sits inside single quotes.)
    if ($0 ~ /^\[\[IgnoredVulns\]\]/) { inside = 1; id = ""; until = "" } # exception: ADR-0000
    next
}
inside && /^id[ \t]*=/ { id = value($0); gsub(/"/, "", id) }
inside && /^ignoreUntil[ \t]*=/ { until = value($0); next }
# Any other line that names the table or its date is an exception written a way
# this reader does not follow (inline, lower case, after a byte-order mark).
tolower($0) ~ /ignoredvulns|ignoreuntil/ { stray = 1 } # exception: ADR-0000
END {
    close_entry()
    if (now < 0) exit
    if (stray) {
        print "bramblestack date check: can\047t read every exception in osv-scanner.toml (one is written a way the check does not follow), so one may end unnoticed. Tell Oskar in your first reply."
    }
    if (unread != "") {
        print "bramblestack date check: can\047t read the end date of " unread " in osv-scanner.toml, so it may never end or end unnoticed. Tell Oskar in your first reply."
    }
    if (due) {
        print "bramblestack date check: osv-scanner.toml has " due (due == 1 ? " exception that ends" : " exceptions that end") " within " window " days or " (due == 1 ? "has" : "have") " ended."
        printf "%s", lines
        print "Tell Oskar in your first reply. The fix is its own pull request: an upgrade, or an extension Oskar approves."
        if (expired) print "Every push and CI run is red until an expired exception is fixed."
    }
}
' "$file" 2>/dev/null

exit 0
