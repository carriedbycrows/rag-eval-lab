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

_TODO: which Arbetsmiljöverket regulations (AFS), where they were downloaded,
and the reuse terms that allow including them here._

## Run it

```bash
uv sync
uv run eval
```

## Results

_TODO: table for all three configurations._

## What I learned

_TODO._
