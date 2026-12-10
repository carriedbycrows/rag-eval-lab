"""Retrieval configurations: each builds a retriever from the chunks once."""

import functools
import json
import re
import subprocess
from collections import Counter
from collections.abc import Callable

import numpy as np

TOP_K = 10  # MRR@10 is the deepest metric, so no configuration needs more

# Pinned to an exact revision so a model update can't silently change results.
DENSE_MODEL = "BAAI/bge-m3"
DENSE_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"
RERANK_MODEL = "BAAI/bge-reranker-v2-m3"
RERANK_REVISION = "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e"
RERANK_DEPTH = 50  # hybrid candidates the cross-encoder re-scores; fixed up front

Retriever = Callable[[str], list[str]]  # question -> chunk ids, best first
Encoder = Callable[[list[str]], np.ndarray]  # texts -> L2-normalised vectors
Reranker = Callable[[str, list[str]], np.ndarray]  # question, texts -> relevance


@functools.cache  # load the model once per run, even when several configurations use it
def bge_m3_encoder() -> Encoder:
    from sentence_transformers import SentenceTransformer  # slow import; only when used

    model = SentenceTransformer(DENSE_MODEL, revision=DENSE_REVISION)

    def encode(texts: list[str]) -> np.ndarray:
        return model.encode(texts, batch_size=8, normalize_embeddings=True)

    return encode


def dense(
    chunks: list[dict], encode: Encoder | None = None, depth: int = TOP_K
) -> Retriever:
    """Rank chunks by cosine similarity between question and chunk embeddings."""
    encode = encode or bge_m3_encoder()
    ids = [c["id"] for c in chunks]
    vectors = encode([c["text"] for c in chunks])

    def retrieve(question: str) -> list[str]:
        scores = vectors @ encode([question])[0]
        return [ids[i] for i in np.argsort(-scores)[:depth]]

    return retrieve


# "2023:3" and "1:12" stay whole; "Bas-P" and "0,35" split in two; "§" is dropped.
TOKEN_RE = re.compile(r"\d+:\d+|\d+|[^\W\d_]+")


def tokenize(text: str) -> list[str]:
    # shortcut: no Swedish stemming or compound splitting; add an analyser if BM25
    # should match inflected forms (decide before looking at eval results)
    return TOKEN_RE.findall(text.lower())


def bm25(
    chunks: list[dict], depth: int = TOP_K, k1: float = 1.5, b: float = 0.75
) -> Retriever:
    """Okapi BM25 over the chunk text, with its standard k1 and b.

    A word repeated in the question counts once. Chunks sharing no word with
    the question are left out, so they can't gain rank credit in a fusion.
    """
    ids = [c["id"] for c in chunks]
    docs = [Counter(tokenize(c["text"])) for c in chunks]
    lengths = np.array([sum(d.values()) for d in docs], dtype=float)
    norm = k1 * (1 - b + b * lengths / lengths.mean())
    df = Counter(term for d in docs for term in d)
    n = len(docs)

    def retrieve(question: str) -> list[str]:
        scores = np.zeros(n)
        for term in set(tokenize(question)):
            if term not in df:
                continue
            idf = np.log((n - df[term] + 0.5) / (df[term] + 0.5) + 1)
            tf = np.array([d[term] for d in docs], dtype=float)
            scores += idf * tf * (k1 + 1) / (tf + norm)
        order = np.argsort(-scores, kind="stable")
        return [ids[i] for i in order[:depth] if scores[i] > 0]

    return retrieve


def rrf(rankings: list[list[str]], k: int = 60) -> list[str]:
    """Reciprocal Rank Fusion: each list adds 1 / (k + rank) to every id in it."""
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, chunk_id in enumerate(ranking, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1 / (k + rank)
    return sorted(scores, key=lambda chunk_id: -scores[chunk_id])


def hybrid(
    chunks: list[dict], encode: Encoder | None = None, depth: int = TOP_K
) -> Retriever:
    """BM25 and dense, each ranking every chunk, merged with RRF."""
    by_dense = dense(chunks, encode, depth=len(chunks))
    by_bm25 = bm25(chunks, depth=len(chunks))

    def retrieve(question: str) -> list[str]:
        return rrf([by_dense(question), by_bm25(question)])[:depth]

    return retrieve


@functools.cache
def bge_reranker() -> Reranker:
    from sentence_transformers import CrossEncoder  # slow import; only when used

    model = CrossEncoder(RERANK_MODEL, revision=RERANK_REVISION)

    def rerank(question: str, texts: list[str]) -> np.ndarray:
        return model.predict([(question, t) for t in texts], batch_size=8)

    return rerank


def reranked_hybrid(
    chunks: list[dict],
    encode: Encoder | None = None,
    rerank: Reranker | None = None,
) -> Retriever:
    """Hybrid's top RERANK_DEPTH candidates, re-scored by a cross-encoder."""
    rerank = rerank or bge_reranker()
    candidates_for = hybrid(chunks, encode, depth=RERANK_DEPTH)
    text = {c["id"]: c["text"] for c in chunks}

    def retrieve(question: str) -> list[str]:
        candidates = candidates_for(question)
        scores = rerank(question, [text[c] for c in candidates])
        return [candidates[i] for i in np.argsort(-scores, kind="stable")[:TOP_K]]

    return retrieve


# Fetched by scripts/fetch-hebbmesh.sh, never committed (AGPL-3.0, ADR-0002).
HEBBMESH_DIR = "data/cache/hebbmesh"
HEBBMESH_ADAPTER = "tools/hebbmesh/retrieve.mjs"


def hebbmesh(chunks: list[dict], engine_dir: str = HEBBMESH_DIR) -> Retriever:
    """HebbMesh v1.7.0: keyword graph with spreading activation, no model (Node).

    Each question runs the adapter once, which compiles the chunks afresh with
    learning off, so no question can change the answer to another.
    """
    corpus = "".join(json.dumps(c, ensure_ascii=False) + "\n" for c in chunks)

    def retrieve(question: str) -> list[str]:
        result = subprocess.run(
            ["node", "--no-warnings", HEBBMESH_ADAPTER, engine_dir, question],
            input=corpus,
            capture_output=True,
            text=True,
            check=True,
            timeout=60,
        )
        ids: list[str] = json.loads(result.stdout)
        return ids[:TOP_K]

    return retrieve
