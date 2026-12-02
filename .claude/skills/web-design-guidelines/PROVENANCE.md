# Provenance

source: https://github.com/vercel-labs/web-interface-guidelines (rules.md)
source: https://github.com/vercel-labs/agent-skills (path skills/web-design-guidelines, the skill this SKILL.md is adapted from)
commit: 434b7f91364665f2f733b310ec54809bf8f37937
modified: yes

`rules.md` is copied from the rules repository at the commit above (2026-10-05). Licence: MIT (`LICENSE`).

`SKILL.md` is rewritten locally from Vercel's skill: it reads the local `rules.md` and never fetches rules from the web, and it adds the bramblestack scope. The upstream commit of the skill it was adapted from was not recorded at hand-over (6 Oct 2026).

Reviewed 6 Oct 2026: markdown only, no scripts, no network access, no MCP servers. Update only on purpose: diff the new `rules.md`, read it, then bump the version in `SKILL.md` and the commit above.
