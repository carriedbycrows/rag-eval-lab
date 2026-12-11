# Hand-over: 2026-12-11, LoCoMo-10 retrieval run (Claude)

## Stage

T0 experiment, building. Branch `locomo-retrieval`, cut from
`claude/relaxed-jepsen-5f38db` (PR #6, not yet merged). Not pushed.

## Done

- Oskar asked for the LoCoMo retrieval run. ADR-0004 records it. LoCoMo's
  licence is CC BY-NC 4.0, read from `LICENSE.txt` in snap-research/locomo by
  a web-fetch agent.
- `scripts/fetch-locomo.sh` pins commit `3eb6f2c` (the latest on main per
  `gh api`) and sha256 `79fa87e9…`. I downloaded the file once to get the hash.
- The scoring copies HebbMesh's `bench/benchmark_v1.7.mjs` (read in
  `data/cache/hebbmesh`): turn text format, evidence parsing (regex
  `D\d+:\d+`), all 5 categories, one conversation per search, hit@5.
  `tools/hebbmesh/retrieve.mjs` already writes the same milestone lines when
  `doc` is `S<n>`.
- Script check on the file: 1,982 questions with evidence (HebbMesh's README
  says 1,982). 282 are multi-hop and 92 open-domain, matching its README.
  3 evidence ids name no turn, and the run prints this.
- `src/rag_eval_lab/locomo.py` and `uv run locomo [config numbers]`.
  `tests/test_locomo.py` has 8 tests on tiny LoCoMo-shaped fixtures. Mutation
  check (my run, after the reviewer found both gaps): sorting sessions as text
  fails `test_sessions_are_in_number_order_so_session_10_comes_after_session_2`,
  and one retriever over all conversations fails
  `test_a_question_searches_only_its_own_conversation`; code restored, 71 passed.
- Timing sample, my run: `score_dataset` per configuration on the first 20
  questions of conversation 0 (419 turns), times include model loading:

  | Configuration | Seconds for 20 questions |
  | --- | --- |
  | 0. BM25 | 0.0 |
  | 1. Dense | 18.7 (loads bge-m3) |
  | 2. Hybrid | 6.2 |
  | 3. Hybrid + reranker | 29.1 (loads the reranker) |
  | 4. HebbMesh | 6.9 |

  The full-run estimate of 45–60 minutes is extrapolated from this: about 1 s
  per question for the reranker and 0.35 s for HebbMesh, times 1,982
  questions, plus encoding 5,882 turns. It is not measured.

## State

pytest (71 passed), ruff, ruff format and mypy green locally. Reviewer PASS on
the second round. Oskar ran `uv run locomo` on 2026-12-11 and pasted the output
in chat: the README table is copied from it. HebbMesh's row matches the five
LoCoMo numbers in HebbMesh's README (hit@5, Rec@5, MRR, multi-hop, open-domain);
hit@10 is not measured. The run took about 52 minutes by its printed times.
Results and drafted lessons are in the README; Oskar edits the lessons.

## Shortcuts

None.

## Next

- Commit and PR (base `main` once PR #6 merges, else stacked on it).
- Open question for later: why dense does worst on adversarial questions
  (0.368) and HebbMesh best (0.812). Not investigated; no claim made.

## Open questions

None.
