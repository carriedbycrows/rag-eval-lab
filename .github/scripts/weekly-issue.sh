#!/bin/sh
# File a failed weekly security run as an issue (bramblestack Engineering
# Foundation, v2.1.7, AC-86). GitHub emails a failed scheduled run only to
# whoever last changed the schedule line, which in these repos is often a
# Claude session, so the failure has to land where Oskar looks: the repo's
# issues.
#
# The first failure opens an issue labelled `weekly-scan`; while that issue is
# open, each later failure adds a comment to it. The text names the security
# job's failed steps and links the run. A run with no failed step to name (the
# job timed out, or the step list can't be read) is filed all the same.
#
# CI's weekly-issue job sets GH_TOKEN, GH_REPO (owner/name), RUN_ID, RUN_URL and
# REF_NAME. It uses the runner's own gh: it reads this run's jobs and writes
# issues and their label, nothing else.

set -u

: "${GH_REPO:?weekly-issue: GH_REPO is not set}"
: "${RUN_ID:?weekly-issue: RUN_ID is not set}"
: "${RUN_URL:?weekly-issue: RUN_URL is not set}"

label=weekly-scan
failed=$(gh api "repos/$GH_REPO/actions/runs/$RUN_ID/jobs" \
    --jq '.jobs[] | select(.name == "security") | .steps[] | select(.conclusion == "failure") | "- " + .name') ||
    failed=""
if [ -z "$failed" ]; then
    failed="- the security job did not finish, or its steps can't be read: open the run"
fi

body="The weekly security run on \`${REF_NAME:-main}\` failed.

Failed steps:
$failed

Run: $RUN_URL

What to do: \"The weekly scan\" in DEVELOPMENT.md."

# The label may already be there; without it the search below finds nothing and
# a new issue is opened, which fails loudly if the label is still missing.
gh label create "$label" --force --color B60205 \
    --description "The weekly security run failed" ||
    echo "weekly-issue: could not create the $label label" >&2

open=$(gh issue list --label "$label" --state open --limit 1 \
    --json number --jq '.[0].number // empty') || exit 1

if [ -n "$open" ]; then
    gh issue comment "$open" --body "$body"
else
    gh issue create --title "Weekly security scan failed" --label "$label" --body "$body"
fi
