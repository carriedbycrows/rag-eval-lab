"""Retrieval configurations: each builds a retriever from the chunks once."""

import functools
import re
from collections import Counter
from collections.abc import Callable

import numpy as np

TOP_K = 10  # MRR@10 is the deepest metric, so no configuration needs more

# Pinned to an exact revision so a model update can't silently change results.
DENSE_MODEL = "BAAI/bge-m3"
DENSE_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"

Retriever = Callable[[str], list[str]]  # question -> chunk ids, best first
Encoder = Callable[[list[str]], np.ndarray]  # texts -> L2-normalised vectors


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


def hybrid(chunks: list[dict], encode: Encoder | None = None) -> Retriever:
    """BM25 and dense, each ranking every chunk, merged with RRF."""
    by_dense = dense(chunks, encode, depth=len(chunks))
    by_bm25 = bm25(chunks, depth=len(chunks))

    def retrieve(question: str) -> list[str]:
        return rrf([by_dense(question), by_bm25(question)])[:TOP_K]

    return retrieve
