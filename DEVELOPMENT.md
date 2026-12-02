# Development

## Before the first push
1. `uv sync --locked` installs Ruff, mypy, pytest and zizmor into `.venv/`, and `uv sync --locked --project tools/scanners` installs Semgrep into `tools/scanners/.venv/`. If this repo kept its own `pyproject.toml` when the kit was added, merge in the kit's settings and run `uv lock` first.
2. Install gitleaks and OSV-Scanner at the versions CI pins in `.github/workflows/ci.yml` (download step), for example from their GitHub releases with the checksums listed there.
3. Turn on the pre-push hook: `git config core.hooksPath .githooks`.
4. After the first pull request's CI run, require `security`, `test` and `gates` on main and read the ruleset back.

## What runs where
- **Before every push (`.githooks/pre-push`):** gitleaks on the pushed commits, Ruff, mypy, the skill check, Semgrep, OSV-Scanner, zizmor and pytest. A missing tool or a failing check stops the push. Never push with `--no-verify`. One standing allowance: when OSV-Scanner can't reach its server (as in cloud workspaces that block it), the hook warns and the push goes on, because CI runs it on the pull request; its findings and other errors still stop the push.
- **On the pull request (CI):** the same scans and tests. CI is the final judge.

## The complexity limit
Ruff fails a function with more than 10 branches (C901, `max-complexity = 10` in `pyproject.toml`). Split the function. Ruff adds a nested function's score to the function around it, so route handlers defined inside an app factory add up: keep each in the module it serves. A line that silences the rule, in any letter case, fails CI's gate-change check unless it names an ADR. There is no limit on a function's length.

## The schema test
`tests/test_schema_rules.py` builds an empty SQLite database from `migrations/*.sql`, in name order, and fails on a table that breaks the design method's schema defaults. Set `MULTI_TENANT` for a product with more than one customer. A link table, whose key is two or more foreign keys (optionally led by `tenant_id` where there is more than one customer), needs no `id`. Each failure ends with its rule's name. A table or column that must break a rule goes in `EXEMPT` under that name, with its reason; the reviewer reads that list, and an entry that excuses nothing fails. Without a `migrations/` folder the test passes, so check that `MIGRATIONS` points at yours.

## Checks that run only in CI
- gitleaks on the whole checked-out tree.
- The docs-only detection and the tests-required check, which need the pull request's diff.
- The gate-change check, in its own required `gates` job, which runs main's copy of the script on the pull request's diff:
  - it fails an added line that skips a test, disables a rule or bypasses this hook, unless the line names an ADR in `docs/adr/` (`exception: ADR-NNNN`);
  - it lists, for the reviewer, the guardrail files the pull request changes (including any `CLAUDE.md`) and any asserts, test functions or CI steps it removes on balance.
- Anything this repo adds that needs staging or production; list it here.

## Semgrep's own folder
- Semgrep has a project and lockfile of its own in `tools/scanners/`, apart from this repo's dependencies. Semgrep requires old versions of mcp, opentelemetry-api and wcmatch that have known vulnerabilities; `tools/scanners/pyproject.toml` overrides them to fixed versions, so no OSV exception is needed. Semgrep uses mcp only in its `semgrep mcp` command and opentelemetry only in its own tracing, and neither CI nor the pre-push hook runs those.
- Because Semgrep then runs with newer packages than it says it supports, `.github/scripts/scanners-still-catch.sh` runs in CI's security job and before every push: it plants a new Semgrep finding and a new secret in a temp folder and fails unless Semgrep and gitleaks each refuse it. A scanner that is missing or crashes fails it too.
- `tools/scanners/pyproject.toml` names Semgrep by a minimum version; `uv.lock` there pins the exact one, and installs use the lock. Dependabot watches `tools/scanners/` with the same 7-day cooldown and changes only that lockfile, so its updates pass the tests-changed check. Remove an override once a Semgrep release allows the fixed version; if a Semgrep update stops working with an override, its scan or the still-catch step fails, and the fix is to adjust the override, never to silence the step.
- `tools/scanners/.venv/` holds installed packages: this repo's `.gitignore` must ignore `.venv/` at any depth (the kit's `.semgrepignore` already does), or the scanners will read it. After pulling a change to `tools/scanners/`, run its install command again; until then the hook runs the Semgrep already installed there. When a repo first takes this change, run `uv sync --locked` as well: it removes the old Semgrep from `.venv/`, which the hook would otherwise find first.
- OSV-Scanner scans both lockfiles. An exception still needs Oskar's approval, a reason, an end date and an ADR.

## The machine CI runs on
CI names its Ubuntu version (`ubuntu-26.04`) on purpose, never `ubuntu-latest`: with "latest", GitHub chooses the day the machine changes, and a new version once failed every pull request's tests for weeks. Moving to a newer version is its own pull request, proven by its CI run. GitHub still updates the image inside a version, so when CI fails on something the change never touched, check whether `main` is red too. GitHub retires old versions on dates it publishes; the quarterly review checks them.

## Merges and the ruleset
- Merging is Oskar's. The guard blocks `gh pr merge`, `--admin`, a `gh api` merge endpoint and GitHub MCP merge tools, also when Oskar asks a session to merge. Open the pull request, mark it ready and stop there. A `gh` call with an option before its command is blocked too: put the command first.
- `python3 scripts/check_ruleset.py OWNER/REPO` reads `main`'s ruleset back through `gh` and names what is missing: a required pull request, no force pushes, no deleting the branch, no bypass actors, and `security`, `test` and `gates` as required checks. It also fails when Dependabot alerts are off, or when the last weekly scan on `main` is more than 8 days old. It changes nothing; fixing the ruleset and the settings is Oskar's, in GitHub.

## The weekly scan
- Every Monday CI's `security` job runs again on `main`, with no tests: OSV-Scanner's database changes without a commit, so a library that was safe when it merged can be reported vulnerable later. The same run can be started by hand on `main` (Actions, CI, "Run workflow"). Started by hand on any other branch, it fails the `test` and `gates` checks on that branch's commit on purpose, so it can never stand in for a pull request's checks; push a commit, or re-run the pull request's CI, to clear them. Turn on Dependabot alerts and security updates in the repo's GitHub settings too: they watch the same lockfiles daily.
- When that run fails, it opens an issue labelled `weekly-scan`, or adds a comment to the open one, naming the failed steps and linking the run. Unlike the pre-push hook, the run has no allowance for an OSV-Scanner that can't reach its server: that is a failure and is filed too. Close the issue once a run passes.
- What to do when the issue opens: merge Dependabot's security update, the pull request that raises the vulnerable package. If there is none, upgrade the package in a pull request of your own.
- A fix released less than 7 days ago can't be locked yet, because `pyproject.toml` holds new releases back 7 days (`exclude-newer`). The issue then stays open until the hold has passed; that is the hold working, not a broken scan. Letting one package skip the hold (uv's `exclude-newer-package`) is an exception that needs Oskar's risk line, an ADR and an end date.
- If the schedule itself stops (the workflow disabled, or the account out of Actions minutes), no issue is filed. `scripts/check_ruleset.py` is what notices; the quarterly review runs it on every repo.

## Dates that run out
- An OSV-Scanner exception ends on its `ignoreUntil` date, and from that day every push and CI run is red. When a Claude Code session starts, `.claude/hooks/warn-dates.sh` reads `osv-scanner.toml` and tells the session about each exception that ends within 14 days or has ended; the session tells Oskar in its first reply. It says nothing when no date is near.
- The fix is its own pull request: upgrade the package and delete the entry, or, when no fix can be installed yet, an extension Oskar approves, recorded in the ADR the line names.
- The check only reads that file and can't stop a session. It expects `id` and `ignoreUntil` each on a line of their own under the table's header; an exception whose date it can't read, or one written another way (inline, lower case), gets a "can't read" line, never silence. To see what it would say on a given day: `sh .claude/hooks/warn-dates.sh 2027-01-20`.

## Claude Code guard and reviewer
- `.claude/settings.json` runs `.claude/hooks/guard-bash.sh` before every Bash command Claude runs, and `.claude/hooks/warn-dates.sh` when a session starts. It blocks `--no-verify` and any `core.hooksPath` other than `.githooks`. Claude may edit `.github/` and `.githooks/` without a prompt; changes to `.claude/` still ask.
- `.claude/agents/reviewer.md` is the read-only reviewer; it follows the review checklist in the installed skill (`.claude/skills/bramblestack-engineering/references/review.md`).
- `.github/pull_request_template.md` starts with a For Oskar section in plain language.
