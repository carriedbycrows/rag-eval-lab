# ADR-0002: HebbMesh as configuration 4 (Node runtime, AGPL tool)

- **Status:** Accepted by Oskar, 2026-12-10 ("Yes, build and run it", in answer
  to a question that named both exceptions).

## Context

HebbMesh v1.7.0 claims strong retrieval with no model at all: keywords plus a
self-adjusting link graph. Running it on our eval set leaves the paved road in
two ways: it needs Node >= 22.5 next to Python, and it is licensed AGPL-3.0.

## Options

1. Run the pinned upstream engine through a small Node adapter, fetched at run
   time and never committed (chosen).
2. Port it to Python: hours of work, and the result would no longer be HebbMesh.
3. Skip it: we'd keep guessing instead of measuring.

## Decision

- `scripts/fetch-hebbmesh.sh` clones tag v1.7.0 into `data/cache/hebbmesh/`
  (gitignored) and fails if the tag no longer points at commit `feaa868`.
- `tools/hebbmesh/retrieve.mjs` is our own code. It feeds the chunks to HebbMesh
  the way HebbMesh's own LoCoMo benchmark feeds dialogue turns, with the same
  options and learning off. Nothing is tuned for this corpus.
- This repo neither copies, modifies nor distributes HebbMesh, so it does
  nothing that triggers the AGPL's obligations on distribution or network use.

## Consequences

- `uv run eval` now needs Node >= 22.5 and the fetch script to have run.
- The adapter's tests use a fake engine, so CI needs Node but not HebbMesh.
- Both are removable in one commit if configuration 4 is dropped.
