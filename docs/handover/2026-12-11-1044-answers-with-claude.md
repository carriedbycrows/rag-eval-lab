# Hand-over: 2026-12-11, answers written and graded by Claude (Claude)

## Stage

T0 experiment, building. Branch `claude/relaxed-jepsen-5f38db`, not yet pushed.

## Done

- Oskar asked about LoCoMo; we agreed to add the answer half of RAG first, on
  our own Swedish questions. LoCoMo is parked (see Next).
- Oskar approved the paid Claude API over a local model: ADR-0003.
- `anthropic==2.17.0` added (Apache-2.0; resolved under the 7-day cooldown).
- `src/rag_eval_lab/answer.py` and `uv run answer`: top 5 paragraphs from
  BM25 and from hybrid + reranker, Opus 5.5 answers citing ids or "Jag vet
  inte.", a second call grades correct/partly/wrong and grounded.
- `eval/unanswerable.jsonl`: 4 questions whose key words (minimilön, lök,
  körkort, föräldrapenning) never appear as words in the corpus. Other words
  do ("barn", "dagar", "köra"), so u03 and u04 are near misses on purpose.
- `tests/test_answer.py`: 13 tests against a fake client; CI never calls the API.
- A failed call (API error, refusal, cut-off or bad grader JSON) becomes an
  `error` row and is counted, so one bad call cannot lose a paid run.
- Oskar reported that he installed `ant`, signed in, and `ant models list` works.

## State

pytest (63 passed), ruff, ruff format and mypy green locally. Reviewer PASS
on the second round. Oskar ran `uv run answer` on 2026-12-11 (output in his
terminal): no errors, about $1.83. BM25 11/30 correct, reranker 26 correct and
3 partly, 4/4 "Jag vet inte" for both. Results and drafted lessons are in the
README; Oskar edits the lessons.

## Shortcuts

- `PRICE_PER_MTOK` in `answer.py`: Opus 5.5 list prices checked 2026-12-11; a
  fallback model may bill differently, so the printed cost is an estimate.

## Exceptions

- `WORKERS = 8` parallel API calls and a 300 s per-call timeout; the reviewer
  confirmed both.

## Next

- Oskar spot-checks two or three grades himself (q09, q17), since Claude
  grades Claude.
- All 3 "partly" answers were two-paragraph questions where the search found
  one paragraph; hit@5 counts these as hits. A recall@5 (all expected
  paragraphs found) column would show it. Not built.
- README on main still says "kontoret" never matched; fix in a separate PR
  (from the 2026-12-10 hand-over).
- LoCoMo retrieval run, if time allows before the T0 expiry (2026-12-16).

## Lessons

- The first review failed on three records I wrote without checking (a spend
  limit, a sign-in, a file name). Write what was seen, and say who saw it.

## Open questions

None.
