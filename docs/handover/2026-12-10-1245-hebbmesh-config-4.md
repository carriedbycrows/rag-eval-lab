# Hand-over: 2026-12-10, HebbMesh as configuration 4 (Claude)

## Stage

T0 experiment, building. Branch `config-4-hebbmesh`, PR #5 open; CI green.

## Done

- Configuration 0, BM25 only, as the baseline HebbMesh claims to beat.
- Configuration 4, HebbMesh v1.7.0: `scripts/fetch-hebbmesh.sh` (pinned commit),
  `tools/hebbmesh/retrieve.mjs` (adapter, same settings as HebbMesh's LoCoMo
  benchmark, learning off), `hebbmesh()` in `retrievers.py`, two adapter tests
  with a fake engine.
- ADR-0002 records Oskar's OK for the Node runtime and the AGPL tool.
- Full `uv run eval`: rows 1–3 unchanged; BM25 0.367 / 0.240, HebbMesh 0.333 / 0.200.
  By kind: HebbMesh exact 7/12, paraphrase 3/18; BM25 exact 8/12, paraphrase 3/18.

## State

All checks green locally and in CI: pytest, ruff, ruff format, mypy.
The adapter tests need `node` on the CI runner (GitHub's Ubuntu image has it).

## Shortcuts

None.

## Lessons

- The reviewer failed a README claim ("can't bridge kontoret and kontor") that I
  wrote without checking: HebbMesh matches word prefixes, and "kontoret" is in
  neither the corpus nor the questions. One-off: trace every claim about a
  tool's behaviour to its source or a run before writing it. Report in
  `docs/reviews/2026-12-10-pr5.md`.

## Next

- `README.md` on main says BM25 "never matched 'kontoret'"; that word isn't in
  the corpus or the questions either. Fix in a separate PR.
- Oskar merges PR #5 once the reviewer passes the fix.

## Open questions

None.
