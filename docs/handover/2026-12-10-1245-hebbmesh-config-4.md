# Hand-over: 2026-12-10, HebbMesh as configuration 4 (Claude)

## Stage

T0 experiment, building. Branch `config-4-hebbmesh`, not pushed.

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

All checks green locally: pytest, ruff, ruff format, mypy. CI not run yet.
The adapter tests need `node` on the CI runner (GitHub's Ubuntu image has it).

## Shortcuts

None.

## Lessons

None.

## Next

- Push and open a PR if Oskar wants configuration 4 kept in the public repo.

## Open questions

None.
