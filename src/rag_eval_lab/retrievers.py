"""Retrieval configurations: each builds a retriever from the chunks once."""

from collections.abc import Callable

import numpy as np

TOP_K = 10  # MRR@10 is the deepest metric, so no configuration needs more

# Pinned to an exact revision so a model update can't silently change results.
DENSE_MODEL = "BAAI/bge-m3"
DENSE_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"

Retriever = Callable[[str], list[str]]  # question -> chunk ids, best first
Encoder = Callable[[list[str]], np.ndarray]  # texts -> L2-normalised vectors


def bge_m3_encoder() -> Encoder:
    from sentence_transformers import SentenceTransformer  # slow import; only when used

    model = SentenceTransformer(DENSE_MODEL, revision=DENSE_REVISION)

    def encode(texts: list[str]) -> np.ndarray:
        return model.encode(texts, batch_size=8, normalize_embeddings=True)

    return encode


def dense(chunks: list[dict], encode: Encoder | None = None) -> Retriever:
    """Rank chunks by cosine similarity between question and chunk embeddings."""
    encode = encode or bge_m3_encoder()
    ids = [c["id"] for c in chunks]
    vectors = encode([c["text"] for c in chunks])

    def retrieve(question: str) -> list[str]:
        scores = vectors @ encode([question])[0]
        return [ids[i] for i in np.argsort(-scores)[:TOP_K]]

    return retrieve
