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

## Run it

```bash
uv sync
./scripts/download-corpus.sh   # fetch the pages into data/raw/ (not committed)
uv run ingest                  # data/chunks.jsonl and data/chunk-index.md
uv run eval
```

## Results

_TODO: table for all three configurations._

## What I learned

_TODO._
