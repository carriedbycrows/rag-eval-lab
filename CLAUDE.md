# This repo follows the bramblestack Engineering Foundation (v2.1.10)

Load the `bramblestack-engineering` skill before any planning, coding, testing, debugging or review here,
and its reference files when their triggers apply. The starter kit installs it, pinned to a foundation
commit, in `.claude/skills/bramblestack-engineering/`. A personal copy in `~/.claude/skills/` overrides it,
so check the loaded skill's heading matches that file's. If it doesn't, or the skill isn't available,
stop and tell Oskar instead of working from memory.

## Where things are
- Project card, tier and stage: `docs/project-card.md`
- Brief and acceptance criteria: `docs/brief.md`; design: `docs/design.md`; test plan: `docs/test-plan.md`
- Decisions: `docs/adr/`; what's next: `docs/roadmap.md`
- Session notes: one new file per session in `docs/handover/` (read the latest before starting)
- Local setup, and the checks that run only in CI: `DEVELOPMENT.md`

## Who approves
Oskar approves the tier, acceptance criteria, paid services, leaving the paved road, a new skill or
plugin (one line), any gate weakening (one risk line), accepted risks, merges and releases. The
`reviewer` agent (`.claude/agents/reviewer.md`, given only the diff and the brief) approves the technical
rest, including CI, hook and test changes, by the skill's review checklist. Every pull request uses
`.github/pull_request_template.md`, whose For Oskar section is all he needs to read. Never ask Oskar
to approve code.

## Never
- Weaken a gate to get green: no skipped tests, lowered thresholds, disabled rules or `--no-verify`.
- Put secrets in code, logs, chats or tickets.
- Change CI, hook or config files through the shell; use the Edit tool.
- Touch production: no deploys, remote database commands or production data outside CI.
- Fix a bug before you know its root cause, or before a test reproduces it (T1, T2).
- Claim a check passed that you didn't see pass.
