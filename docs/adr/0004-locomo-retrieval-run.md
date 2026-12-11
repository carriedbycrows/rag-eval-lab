# ADR-0004: LoCoMo-10 as a second, English dataset (CC BY-NC 4.0)

- **Status:** Accepted by Oskar, 2026-12-11 ("now do the LoCoMo retrieval run",
  after the licence was flagged as probably non-commercial and to be checked,
  and fetching at run time was proposed).

## Context

HebbMesh claims 74.3% hit@5 on LoCoMo-10, an English benchmark of 10 long
conversations. On our Swedish regulations it found 10 of 30. Running every
configuration on LoCoMo checks the claim, shows how the other searches do on
chat, and adds a second dataset to a project about Swedish regulations.

LoCoMo ([snap-research/locomo](https://github.com/snap-research/locomo),
Maharana et al., ACL 2024) is licensed CC BY-NC 4.0: non-commercial use only,
with attribution.

## Options

1. Fetch it at run time, pinned to commit and checksum, and never commit it
   (chosen). The repo holds only our code and our measured scores.
2. Commit the file: redistribution under NC terms in a public repo, avoided.
3. Skip LoCoMo: the HebbMesh claim stays untested.

## Decision

- `scripts/fetch-locomo.sh` downloads `data/locomo10.json` at commit
  `3eb6f2c` into `data/cache/locomo/` (gitignored) and fails on any other
  checksum.
- `uv run locomo` scores configurations 0–4 by HebbMesh's own protocol
  (`bench/benchmark_v1.7.mjs`): every question with evidence (1,982, all five
  categories), each searching only its own conversation, one chunk per turn
  written as `(date) Speaker: text [image: caption]`, hit@5 when any evidence
  turn is in the top 5. Nothing is tuned for LoCoMo.
- The README credits the dataset and its licence.

## Consequences

- The project is no longer Swedish-only; the project card says so.
- This is learning and CV use, which is non-commercial. Commercial use of the
  dataset or anything adapted from it would need another licence.
- Removable in one commit: the script, `locomo.py`, its tests and this ADR.
