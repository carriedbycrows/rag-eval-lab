# rag-eval-lab

How much does retrieval quality improve, step by step, on a Swedish technical
document set? This repo measures three retrieval configurations on the same
hand-written eval set:

1. Dense only (multilingual embedding model)
2. Hybrid: BM25 + dense, merged with Reciprocal Rank Fusion
3. Hybrid + cross-encoder reranker
4. [HebbMesh](https://github.com/victormunoz-sec/hebbmesh) v1.7.0: keywords
   plus a link graph, no model at all (with plain BM25 as a baseline row)

Metrics: hit@5 and MRR@10. Retrieval runs locally with no paid APIs. A
separate step, `uv run answer`, has Claude write and grade answers from the
retrieved paragraphs; that one uses the paid Claude API
([ADR-0003](docs/adr/0003-claude-api-for-answers.md)).

## Why

A learning experiment: retrieval is the part of RAG that most often fails
quietly, and the only way to know whether a change helps is to measure it.

## Corpus and licence

Four regulations from Arbetsmiljöverket (the Swedish Work Environment
Authority), as published on av.se on 2026-12-02:

| Regulation | Title | Chunks |
| --- | --- | --- |
| [AFS 2023:1](https://www.av.se/arbetsmiljoarbete-och-inspektioner/publikationer/foreskrifter/afs-20231/) | Systematiskt arbetsmiljöarbete | 16 |
| [AFS 2023:2](https://www.av.se/arbetsmiljoarbete-och-inspektioner/publikationer/foreskrifter/afs-20232/) | Planering och organisering av arbetsmiljöarbete | 95 |
| [AFS 2023:3](https://www.av.se/arbetsmiljoarbete-och-inspektioner/publikationer/foreskrifter/afs-20233/) | Projektering och byggarbetsmiljösamordning | 132 |
| [AFS 2023:12](https://www.av.se/arbetsmiljoarbete-och-inspektioner/publikationer/foreskrifter/afs-202312/) | Utformning av arbetsplatser | 160 |

**Reuse.** Arbetsmiljöverket states that copyright does not apply to its
regulation texts, but does apply to the illustrations and images in them
([Om webbplatsen](https://www.av.se/om-oss/om-webbplatsen/), section
"Föreskrifter – AFS:ar"). This matches 9 § of the Swedish Copyright Act
(1960:729). So this repo contains the extracted text only: the downloaded
pages, with their images, are never committed. Appendices (bilagor) are left
out, because one of them quotes a SIS standard that is under copyright.

**Chunks.** One chunk per paragraph (§), including its allmänna råd, with
IDs like `afs-2023-12:kap3:49§` (`afs-2023-1:5§` for regulations without
chapters). See [data/chunk-index.md](data/chunk-index.md).

## Eval set

[eval/questions.jsonl](eval/questions.jsonl): 30 Swedish questions, each with
the chunk ID(s) that answer it. 12 are `exact` (they cite a § number or a
defined term) and 18 are `paraphrase` (everyday wording, little overlap with
the regulation's own words). They are spread over all four regulations, and 4
need two chunks.

The questions were drafted by Gemini from the chunks, using
[eval/gemini-prompt.md](eval/gemini-prompt.md). They were then checked by
script (every expected ID exists, every evidence quote is in its chunk), by
reading each chunk that could compete with the expected one, and reviewed by
me.

## Run it

```bash
uv sync
./scripts/download-corpus.sh   # fetch the pages into data/raw/ (not committed)
./scripts/fetch-hebbmesh.sh    # HebbMesh v1.7.0 into data/cache/ (needs Node >= 22.5)
uv run ingest                  # data/chunks.jsonl and data/chunk-index.md
uv run eval                    # the results table, about 9 minutes
uv run ask                     # type a question, see what each method finds
./scripts/fetch-locomo.sh       # LoCoMo-10 into data/cache/ (not committed)
uv run locomo                  # configurations 0-4 on LoCoMo, about an hour
```

`uv run ask` loads the models once (about a minute), then shows the top 5
paragraphs from BM25, dense, hybrid and hybrid + reranker for each question
you type. Type an eval id such as `q14` to run that question with its right
answer marked ✓.

### Answers (paid)

```bash
ant auth login                 # once; or set ANTHROPIC_API_KEY in your shell
uv run answer                  # answers + grades for BM25 and hybrid + reranker
```

For each question, Claude (Opus 5.5) gets the top 5 paragraphs and answers
from those alone, citing paragraph ids, or replies "Jag vet inte". A second
Claude call grades the answer against the paragraph that really holds it:
correct, partly or wrong, and grounded (every claim backed by the paragraphs it
was given). [eval/unanswerable.jsonl](eval/unanswerable.jsonl) adds 4
questions the regulations can't answer, where "Jag vet inte" is the only right
reply. The run prints its token count and an estimated cost, and writes every
answer to `data/answers.jsonl`.

## Results

Output of `uv run eval` on an M1 Pro (30 questions, 403 chunks):

| Configuration | hit@5 | 95% interval | exact | paraphrase | MRR@10 |
| --- | --- | --- | --- | --- | --- |
| 0. BM25 only (baseline) | 11/30 (0.367) | 0.20 to 0.53 | 8/12 | 3/18 | 0.240 |
| 1. Dense (bge-m3) | 27/30 (0.900) | 0.77 to 1.00 | 11/12 | 16/18 | 0.782 |
| 2. Hybrid (BM25 + dense, RRF) | 20/30 (0.667) | 0.50 to 0.83 | 11/12 | 9/18 | 0.495 |
| 3. Hybrid + reranker (bge-reranker-v2-m3) | 29/30 (0.967) | 0.90 to 1.00 | 12/12 | 17/18 | 0.830 |
| 4. HebbMesh v1.7.0 (no model) | 10/30 (0.333) | 0.17 to 0.50 | 7/12 | 3/18 | 0.200 |

The 95% interval is a bootstrap: the 30 questions are redrawn with replacement
10,000 times, and the interval holds the middle 95% of the scores that come
out. "exact" questions use the regulation's own words or numbers; "paraphrase"
questions were written to avoid them.

### Limits

- **30 questions is few.** One question moves hit@5 by 0.033. Dense (27) and
  hybrid + reranker (29) differ by two questions and their intervals overlap,
  so this run can't say the reranker is better at finding the paragraph. The
  gaps it can show are the big ones: BM25 and HebbMesh against dense. Plain
  hybrid against dense (20 against 27) sits in between: the intervals overlap
  a little, so read it as likely, not settled.
- **A model wrote the questions.** Gemini drafted them from the paragraphs, and
  18 of 30 were written to share few words with the text. That favours
  meaning-based search and counts against keyword search. Real questions from
  people at work would have a different mix.
- **BM25 is untuned.** It has no Swedish stop-word list, stemming or compound
  splitting. The hybrid result says what happens when this BM25 is added to
  dense, not what hybrid search can do. I chose not to tune it after seeing
  the scores, because the same 30 questions would then be both the tuning set
  and the test.

HebbMesh runs as published: the chunks are fed in the way its own LoCoMo
benchmark feeds dialogue turns, with the same settings and learning off, and
nothing is tuned for this corpus ([ADR-0002](docs/adr/0002-hebbmesh-config-4.md)).
Its code is AGPL-3.0, so it is fetched at run time and never committed.

BM25 is plain Okapi BM25 (k1 1.5, b 0.75) on lowercased words and numbers,
with no Swedish stemming or compound splitting. RRF uses k=60 with equal
weight for both lists, fused over every chunk.

The reranker re-scores hybrid's top 50 candidates (a depth fixed before any
results were seen) and keeps the best 10.

Models, both pinned to an exact revision and downloaded on the first run into
the Hugging Face cache, never into this repo:

- dense: [BAAI/bge-m3](https://huggingface.co/BAAI/bge-m3), MIT, revision `5617a9f`, about 2.3 GB
- reranker: [BAAI/bge-reranker-v2-m3](https://huggingface.co/BAAI/bge-reranker-v2-m3), Apache-2.0, revision `953dc6f`, about 2.1 GB

A full `uv run eval` takes about 9 minutes on an M1 Pro, most of it the
reranker.

### Answers

Output of `uv run answer` on 2026-12-11 (30 questions with an answer, 4
without; Claude Opus 5.5 answers and grades). The run cost about $1.83.

| Search | Correct | Partly | Wrong | Grounded | Said "Jag vet inte" when it should | Errors |
| --- | --- | --- | --- | --- | --- | --- |
| 0. BM25 only | 11/30 | 0/30 | 19/30 | 12/12 | 4/4 | 0 |
| 3. Hybrid + reranker | 26/30 | 3/30 | 1/30 | 30/30 | 4/4 | 0 |

"Wrong" includes saying "Jag vet inte" to a question that has an answer: 18 of
BM25's 19. Grounded counts only the answers that were graded, so it leaves
those out. Claude grades Claude here, so treat the grounded column as a
second opinion, not proof. Every answer and its grade is in
[data/answers.jsonl](data/answers.jsonl).

## LoCoMo: the same searches on English conversations

HebbMesh reports 74.3% hit@5 on [LoCoMo-10](https://github.com/snap-research/locomo)
(Maharana et al., "Evaluating Very Long-Term Conversational Memory of LLM
Agents", ACL 2024): 10 long English chats between two people, with 1,982
questions whose answers sit in known dialogue turns. `uv run locomo` runs
configurations 0–4 on it by HebbMesh's own protocol
([ADR-0004](docs/adr/0004-locomo-retrieval-run.md)):

- every question with evidence, in all five categories (multi-hop, temporal,
  open-domain, single-hop, adversarial), searching only its own conversation;
- one chunk per turn, written `(date) Speaker: text [image: caption]`;
- hit@5 when any evidence turn is in the top 5; recall@5 is the share of a
  question's evidence turns in the top 5.

Nothing is tuned for LoCoMo. `uv run locomo 0 4` runs only the
configurations named.

**Licence.** LoCoMo is CC BY-NC 4.0 (non-commercial, with attribution).
`scripts/fetch-locomo.sh` downloads it at a pinned commit and checksum, and
it is never committed here.

### LoCoMo results

Output of `uv run locomo` on an M1 Pro, 2026-12-11 (1,982 questions, 5,882
turns; category columns are hit@5):

| Configuration | hit@5 | recall@5 | MRR@10 | Multi-hop | Temporal | Open-domain | Single-hop | Adversarial |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0. BM25 only (baseline) | 0.526 | 0.484 | 0.395 | 0.319 | 0.586 | 0.272 | 0.579 | 0.565 |
| 1. Dense (bge-m3) | 0.575 | 0.520 | 0.424 | 0.578 | 0.692 | 0.391 | 0.659 | 0.368 |
| 2. Hybrid (BM25 + dense, RRF) | 0.622 | 0.568 | 0.462 | 0.521 | 0.738 | 0.348 | 0.687 | 0.534 |
| 3. Hybrid + reranker (bge-reranker-v2-m3) | 0.805 | 0.748 | 0.681 | 0.794 | 0.850 | 0.543 | 0.869 | 0.713 |
| 4. HebbMesh v1.7.0 (no model) | 0.743 | 0.689 | 0.555 | 0.603 | 0.720 | 0.446 | 0.794 | 0.812 |

Questions per category: multi-hop 282, temporal 321, open-domain 92,
single-hop 841, adversarial 446.

HebbMesh's row matches all five LoCoMo numbers in its own README that we also
measure, to the decimal: 74.3% hit@5, 68.9% recall@5, MRR 0.555, 60.3%
multi-hop and 44.6% open-domain. (Its 81.5% hit@10 we don't measure.)
So its claim holds, and our adapter feeds it the same input as its benchmark.

The run took about 52 minutes: reranker 1,880 s, HebbMesh 906 s, dense 167 s,
hybrid 155 s, BM25 1 s. Our adapter starts Node and rebuilds HebbMesh's graph
for every question, which likely accounts for most of HebbMesh's time; that is
not measured. HebbMesh's own benchmark requires under 10 ms per question.

## What I learned

I started this knowing little more than what RAG stands for.

- The first step of RAG is finding the right paragraph, before any AI writes
  an answer. You can measure that step, and the numbers didn't go the way I
  expected.
- Meaning-based search (dense) was good with everyday Swedish and bad with
  numbers. It mixed up AFS 2023:2 and AFS 2023:3. Keyword search (BM25) only
  finds exact words, so "kontoret" never matched "kontor" in the regulation.
- I expected two search methods together to beat one. Here they didn't. Adding
  BM25 to dense dropped hit@5 from 27 to 20 of 30, all of it on paraphrased
  questions (16 of 18 down to 9), because small words like "får" and "på"
  pushed unrelated paragraphs up the keyword list. That is a weakness of my
  plain BM25 (no stop-word list), not proof that hybrid search is worse.
- The reranker reads the question and each paragraph together. It found 29 of
  30 against dense's 27, which is too small a gap to call on 30 questions, and
  a full run took several times longer.
- A score without its question count misleads. 0.90 against 0.97 looked like a
  result until I saw it was two questions.
- Retrieval never says "I don't know". I asked a nonsense question about onions
  and still got five confident answers. I expected an AI given those to make
  up an answer with sources that don't back it up. When I added that step, it
  didn't: told to answer only from the paragraphs, Claude said "Jag vet inte"
  to all four trick questions, and to 18 real questions where BM25 had found
  the wrong paragraphs.
- The answers were exactly as good as the search. BM25 found the right
  paragraph for 11 questions, and Claude answered those same 11 correctly.
  The reranker found 29, and gave 26 correct answers and 3 half-answers.
- The 3 half-answers taught me something about my own metric. Each question
  needed two paragraphs, and the search found only one. hit@5 counts that as
  a hit, so it made the reranker look better than the answers turned out.
- HebbMesh claims 74% on an English conversation benchmark with no model at
  all. Here it found 10 of 30, one fewer than plain BM25. On paraphrased
  questions both found 3 of 18; dense found most of them. Its tricks for
  conversations (who spoke, the turns around a message) have nothing to work
  with in regulations. Retrieval without a model works when the question uses
  the document's words.
- Then I ran HebbMesh on the English conversations it was built for, and
  got its 74.3% to the decimal. On chat it beat dense and hybrid search
  with no model at all, and was the best of all five on the trick
  (adversarial) questions. On my regulations it got 33%. A benchmark score
  belongs to its dataset, not to the method.
- The reranker still won overall on LoCoMo (80.5% against HebbMesh's
  74.3%), and in every question type except adversarial.
- The order of the cheaper methods flipped between datasets. On Swedish
  regulations dense beat hybrid (0.90 against 0.67). On English chat hybrid
  beat dense (0.62 against 0.58), and plain BM25 came close (0.53). One
  benchmark can't tell you which search suits your own data.
