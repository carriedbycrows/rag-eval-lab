"""Read main's ruleset back: does GitHub itself protect the default branch?

    python3 scripts/check_ruleset.py OWNER/REPO     asks GitHub through gh (read only)
    python3 scripts/check_ruleset.py < rulesets.json     judges a saved answer

Passes only when the rulesets that are active on the default branch together
require a pull request, block force pushes and deleting the branch, list no
bypass actors, and require the checks `security`, `test` and `gates`. Anything
else is named, one line each, and the exit code is 1. It changes nothing.

Given OWNER/REPO it also reads two things a ruleset can't show (v2.1.7): that
Dependabot alerts are on, and that CI's weekly security run on main last ran
within 8 days. A schedule that has stopped (the workflow disabled, or Actions
minutes used up) files no issue, so this is where it gets noticed. A run counts
whether it passed or failed: a failed one has already opened an issue.

The default branch is taken to be `main`. Classic branch protection is not read:
a repo protected only that way is reported as having no ruleset.
"""

import calendar
import datetime
import fnmatch
import json
import re
import subprocess
import sys
import time
from typing import Any

REQUIRED_CHECKS = ("security", "test", "gates")
REQUIRED_RULES = {
    "pull_request": "a pull request is not required",
    "non_fast_forward": "force pushes are not blocked",
    "deletion": "deleting the branch is not blocked",
}
# GitHub's two special names, and the branch itself; other entries are patterns.
MAIN = "refs/heads/main"
ALWAYS = ("~DEFAULT_BRANCH", "~ALL")
# The weekly run may be a day late before it counts as stopped.
WEEKLY_RUN_MAX_DAYS = 8
SCHEDULED_RUNS = "actions/workflows/ci.yml/runs?event=schedule&branch=main&per_page=1"
GITHUB_TIME = "%Y-%m-%dT%H:%M:%SZ"
REPO = re.compile(r"^[A-Za-z0-9_.][A-Za-z0-9_.-]*/[A-Za-z0-9_.][A-Za-z0-9_.-]*$")


def names_main(patterns: list[str]) -> bool:
    """Whether a list of ref names or patterns takes in main, as fnmatch reads them."""
    return any(p in ALWAYS or fnmatch.fnmatchcase(MAIN, p) for p in patterns)


def protects_main(ruleset: dict[str, Any]) -> bool:
    """An active branch ruleset whose conditions take in main and don't exclude it."""
    names = (ruleset.get("conditions") or {}).get("ref_name") or {}
    return (
        ruleset.get("enforcement") == "active"
        and ruleset.get("target") == "branch"
        and names_main(names.get("include") or [])
        and not names_main(names.get("exclude") or [])
    )


def bypass_problems(ruleset: dict[str, Any]) -> list[str]:
    name = ruleset.get("name", "a ruleset")
    if ruleset.get("bypass_actors") is None:
        return [f"{name}: bypass actors can't be read with this login"]
    actors = len(ruleset["bypass_actors"])
    if actors:
        return [f"{name}: {actors} bypass actor{'s' if actors > 1 else ''} listed"]
    return []


def problems(rulesets: list[dict[str, Any]]) -> list[str]:
    """What is missing, in plain words; empty when main is protected."""
    active = [ruleset for ruleset in rulesets if protects_main(ruleset)]
    if not active:
        return ["no active ruleset protects main"]
    found = [problem for ruleset in active for problem in bypass_problems(ruleset)]
    rules = [rule for ruleset in active for rule in ruleset.get("rules", [])]
    kinds = {rule.get("type") for rule in rules}
    found += [text for kind, text in REQUIRED_RULES.items() if kind not in kinds]
    required = {
        check.get("context")
        for rule in rules
        if rule.get("type") == "required_status_checks"
        for check in (rule.get("parameters") or {}).get("required_status_checks", [])
    }
    missing = [check for check in REQUIRED_CHECKS if check not in required]
    if missing:
        found.append(f"required check missing: {', '.join(missing)}")
    return found


def alert_problems(answer: Any) -> list[str]:
    """GitHub answers the alerts setting with no body when on, and 404 when off."""
    return ["Dependabot alerts are off"] if answer is None else []


def schedule_problems(answer: Any, now: datetime.datetime) -> list[str]:
    """Whether the newest scheduled CI run on main is recent enough."""
    runs = (answer or {}).get("workflow_runs") or []
    if not runs:
        return ["weekly run: no scheduled run on main yet"]
    # GitHub's times are UTC and end in "Z"; read this way, any Python 3.9+ will do.
    created = calendar.timegm(time.strptime(runs[0]["created_at"], GITHUB_TIME))
    days = (now.timestamp() - created) / 86400
    if days > WEEKLY_RUN_MAX_DAYS:
        return [f"weekly run: the last scheduled run on main was {int(days)} days ago"]
    return []


def ask_github(path: str, *, may_be_absent: bool = False) -> Any:
    """One read through gh: a GET, which is what `gh api PATH` does by default.

    With `may_be_absent`, a 404 is an answer (None) and not an error. Any other
    failure, such as no login or a 403, stops the check with gh's own message.
    GitHub may also answer 404 to a login that can't see the setting, which then
    reads as "off": a wrong failure, never a wrong "ok".
    """
    done = subprocess.run(
        ["gh", "api", path], check=False, capture_output=True, text=True
    )
    if done.returncode == 0:
        return json.loads(done.stdout) if done.stdout.strip() else {}
    if may_be_absent and "(HTTP 404)" in done.stderr:
        return None
    sys.stderr.write(done.stderr)
    raise subprocess.CalledProcessError(done.returncode, ["gh", "api", path])


def read(repo: str) -> list[dict[str, Any]]:
    """Every ruleset in full: the list leaves out the rules and the bypass actors."""
    listed = ask_github(f"repos/{repo}/rulesets")
    return [ask_github(f"repos/{repo}/rulesets/{ruleset['id']}") for ruleset in listed]


def main(arguments: list[str]) -> int:
    if arguments and not REPO.match(arguments[0]):
        print("usage: check_ruleset.py OWNER/REPO, or a rulesets JSON list on stdin")
        return 2
    rulesets = read(arguments[0]) if arguments else json.load(sys.stdin)
    found = problems(rulesets)
    for problem in found:
        print(problem)
    if not found:
        print(f"ok: main requires a pull request and {', '.join(REQUIRED_CHECKS)}")
    if not arguments:
        return 1 if found else 0
    repo = arguments[0]
    alerts = ask_github(f"repos/{repo}/vulnerability-alerts", may_be_absent=True)
    scheduled = ask_github(f"repos/{repo}/{SCHEDULED_RUNS}", may_be_absent=True)
    now = datetime.datetime.now().astimezone()
    beyond = alert_problems(alerts) + schedule_problems(scheduled, now)
    for problem in beyond:
        print(problem)
    if not beyond:
        print("ok: Dependabot alerts are on, and the weekly run ran within 8 days")
    return 1 if found or beyond else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
