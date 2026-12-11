# Hand-over: 2026-12-11, counts, intervals and per-kind scores in the eval table (Claude)

## Stage

T0 experiment, building. Branch `claude/eval-intervals`.

## Done

- Oskar asked for this after an audit of the project against his notes on
  evaluating AI features: the README drew conclusions that 30 questions can't
  carry.
- `uv run eval` now prints hit@5 as a count ("27/30 (0.900)"), a bootstrap 95%
  interval (10,000 redraws of the questions, fixed seed) and one column per
  question kind (exact, paraphrase). MRR@10 is unchanged.
- `eval.py`: `judge` returns one (hit, reciprocal rank) pair per question, so
  each retriever still runs once per question; `score` is kept and built on
  it. New: `hits_by_kind`, `bootstrap_interval`, `summarize`.
- README: the new results table, a "Limits" section (30 questions is few, a
  model wrote them, BM25 is untuned), and the hybrid and reranker lessons
  reworded. One lesson added ("A score without its question count misleads");
  it is drafted by Claude, for Oskar to keep, edit or cut.

## State

I ran `uv run eval` on Oskar's Mac on 2026-12-11 with this branch's code: the
hit@5 and MRR@10 values match the README on main exactly, and the README table
is that run's output. pytest (70 passed after the review fixes), ruff, ruff format and mypy green
locally. Mutation checks, each making the named test fail: percentiles set to
[50, 50] (`test_bootstrap_interval_surrounds_the_mean_and_repeats_exactly`,
`test_bootstrap_interval_narrows_with_more_questions`); every question counted
as a hit (`test_hits_by_kind_counts_hits_and_questions_per_kind`); the
interval's upper bound dropped from the table
(`test_table_shows_counts_interval_and_each_kind`).

The reviewer's first round failed one README sentence (it said the run shows
plain hybrid worse than dense, though their intervals overlap); the sentence
is softened. Its surviving mutations led to three test changes: kinds given
out of order, a seed that changes the interval, and a test for `summarize`.
Still unpinned: the 95% level itself, and hit@5 against hit@10 in `judge`.

## Shortcuts

None new.

## Exceptions

None.

## Next

- Not built, on purpose: a BM25 row with Swedish stop words removed. Adding it
  after seeing the scores would tune on the test questions; it needs new
  questions first. The README's Limits section says so.
- A paired comparison (how many questions two configurations disagree on)
  would be a sharper test than overlapping intervals. Not built.
- Still open from earlier hand-overs: the "kontoret" line in the README, a
  recall@5 column, the LoCoMo run. T0 expiry is 2026-12-16.

## Lessons

- The repo pins Foundation v2.1.10; the skill loaded in this session was
  v2.1.12. The two SKILL.md bodies were identical (diff run), so work went on
  and Oskar was told. Decision: one-off.

## Open questions

None.
