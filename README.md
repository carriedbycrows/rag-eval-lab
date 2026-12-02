# rag-eval-lab

How much does retrieval quality improve, step by step, on a Swedish technical
document set? This repo measures three retrieval configurations on the same
hand-written eval set:

1. Dense only (multilingual embedding model)
2. Hybrid: BM25 + dense, merged with Reciprocal Rank Fusion
3. Hybrid + cross-encoder reranker

Metrics: hit@5 and MRR@10. Everything runs locally; no paid APIs.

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
uv run ingest                  # data/chunks.jsonl and data/chunk-index.md
uv run eval                    # the results table, about 9 minutes
uv run ask                     # type a question, see what each method finds
```

`uv run ask` loads the models once (about a minute), then shows the top 5
paragraphs from BM25, dense, hybrid and hybrid + reranker for each question
you type. Type an eval id such as `q14` to run that question with its right
answer marked ✓.

## Results

Output of `uv run eval` on an M1 Pro (30 questions, 403 chunks):

| Configuration | hit@5 | MRR@10 |
| --- | --- | --- |
| 1. Dense (bge-m3) | 0.900 | 0.782 |
| 2. Hybrid (BM25 + dense, RRF) | 0.667 | 0.495 |
| 3. Hybrid + reranker (bge-reranker-v2-m3) | 0.967 | 0.830 |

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

## What I learned

I started this knowing little more than what RAG stands for.

- The first step of RAG is finding the right paragraph, before any AI writes
  an answer. You can measure that step, and the numbers didn't go the way I
  expected.
- Meaning-based search (dense) was good with everyday Swedish and bad with
  numbers. It mixed up AFS 2023:2 and AFS 2023:3. Keyword search (BM25) only
  finds exact words, so "kontoret" never matched "kontor" in the regulation.
- I expected two search methods together to beat one. They didn't. Adding BM25
  to dense dropped hit@5 from 0.90 to 0.67, because small words like "får" and
  "på" pushed unrelated paragraphs up the keyword list.
- The reranker reads the question and each paragraph together. It got the best
  score (0.97), but a full run took several times longer.
- Retrieval never says "I don't know". I asked a nonsense question about onions
  and still got five confident answers. Give those to an AI and you get an
  answer with sources that don't back it up.
