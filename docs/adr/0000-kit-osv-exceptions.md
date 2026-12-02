# ADR 0000: OSV-Scanner exceptions the starter kit carries

Date: 22 Oct 2026. Status: accepted by Oskar, 22 Oct 2026. Number 0000 is reserved for decisions the
bramblestack starter kit installs into every repo; a repo's own ADRs start at 0001. This file is kept
identical in the foundation repo and the kit, and each exception line in `osv-scanner.toml` names it
(`exception: ADR-0000`), which CI's gate-change check requires.

## Context
After the kit's lockfile was last updated (Semgrep 1.179.0, 9 Oct 2026), three advisories were published
against packages in it. OSV-Scanner then blocked the first push of every new Local-first repo (found in
Lookout, which recorded the same exceptions):
- certifi 2026.7.22, critical (PYSEC-2026-4320, GHSA-6q48-6c7w-9gw2): the CA bundle includes emSign roots
  whose intermediate keys were compromised. Fixed in 2026.10.19, uploaded 20 Oct 2026 02:24 UTC, which the
  7-day cooldown holds back until 27 Oct 2026.
- mcp 1.29.0, moderate (GHSA-84m7-p3x7-pcfv; CVSS 3.1 score 7.5): unbounded sessions in its HTTP transport. Fixed in 1.30.0.
- opentelemetry-api 1.37.0, moderate (GHSA-xcq7-p3pf-p88h): unbounded tracestate parsing. Fixed in 1.45.1.

All three come in only through Semgrep, a development tool. Every Semgrep release up to 1.182.1
(22 Oct 2026) pins `mcp==1.29.0` and `opentelemetry-api~=1.37.0`, so no update can clear those two yet.
mcp is used only by `semgrep mcp`, and opentelemetry only by Semgrep's own tracing; neither CI nor the
pre-push hook runs them, and no product code depends on them.

## Options
1. Exceptions with short expiry dates, in the kit and the foundation repo. Risk: a vulnerable dev-tool
   package stays installed until the dates; the scan stays on for everything else.
2. Lift the 7-day cooldown for certifi. Rejected: it weakens a gate (non-negotiable 10).
3. Install Semgrep as a separately pinned tool so project lockfiles don't carry its dependencies. A design
   change to CI, the hook, the kit and the tests; every Local-first repo stays blocked meanwhile.

## Decision
Option 1, approved by Oskar on 22 Oct 2026:
- certifi until 2026-10-28, one entry (GHSA-6q48-6c7w-9gw2, which also covers its alias PYSEC-2026-4320).
  **Done 27 Oct 2026:** both lockfiles moved to certifi 2026.10.19 once it cleared the cooldown, and the entry
  was removed from both `osv-scanner.toml` copies; OSV-Scanner passes without it.
- mcp and opentelemetry-api until 2027-01-31, or sooner when Semgrep loosens its pins and Dependabot moves
  them.
- Semgrep moves from 1.179.0 to 1.181.0, the newest release past the cooldown, so the kit starts from it.

## Consequences
- New Local-first repos pass OSV-Scanner on their first push; the exceptions expire on their own and the
  scan fails again if nothing removed the need.
- Each removal is a lockfile update plus deleting the matching entries in both `osv-scanner.toml` copies.
- Option 3 stays open if Semgrep's pins keep blocking fixes.

## Added 30 Nov 2026
Accepted by Oskar on 30 Nov 2026 ("Yes to both", to the question whether to accept the six until 31 Jan 2027).
Six more advisories were published between 27 Oct and 20 Nov 2026 against packages Semgrep pins, and
OSV-Scanner blocked every pull request (found on foundation pull request #45; Dependabot's #44 had been red
since 10 Nov). Semgrep 1.186.0, the newest release past the cooldown, still pins all three packages (checked
with `uv lock --upgrade-package semgrep` in a scratch copy), so no update clears them.
- mcp 1.29.0, fixed in 1.30.0: GHSA-qx49-fqc8-xw99 (high; an OAuth client can send credentials to a server
  the MCP server chose), GHSA-5h93-6whr-6q8j (HTTP client follows cross-origin redirects with its headers),
  GHSA-rwrf-2pqf-9j8j (client fetches server-chosen schema URLs), GHSA-w4fh-qvv9-3v23 (server accepts tokens
  issued for another service). Same reason as above: only `semgrep mcp` uses mcp.
- opentelemetry-api 1.37.0, fixed in 1.45.2: GHSA-mf5v-w3w3-f6cg (slow traceparent parsing). Same reason as
  above: only Semgrep's own tracing uses it.
- wcmatch 8.5.2, fixed in 11.2: GHSA-53pm-wgxf-c6qf (matching a crafted file name against a multi-star
  pattern is slow). Unlike the others this may run during a scan, when Semgrep matches file names; it needs
  someone able to add files to the repo, and the effect is a slow or timed-out scan, not a leak.

All six run until 2027-01-31, the date of the two above, or sooner when Semgrep loosens its pins. Option 3
grows more attractive with each round.

## Added 1 Dec 2026
From v2.1.3 the kit's session-start check (`.claude/hooks/warn-dates.sh`) reads this table's name to find the
dates, and the foundation's tests for it imitate entries. CI's gate-change check reads any added line with the
table's name as a new exception, so those lines name this ADR. They add no exception and need no end date.

## Closed 1 Dec 2026 (foundation v2.1.6, ADR 0015)
Option 3 was taken, with Launchpad's refinement: Semgrep has a lockfile of its own in `tools/scanners/`, where
mcp, opentelemetry-api and wcmatch are overridden to fixed versions. All eight entries were removed from both
`osv-scanner.toml` copies; OSV-Scanner passes on every lockfile without them. The kit ships no exception. This
file stays in the kit because lines in the session-start date check, and the commented example in
`osv-scanner.toml`, name it.
