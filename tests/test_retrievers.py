"""Retrieval configurations, tested with a tiny fake encoder (no model download)."""

import numpy as np

from rag_eval_lab.retrievers import TOP_K, dense

WORDS = ["brand", "dörr", "ramp", "rast"]


def fake_encode(texts: list[str]) -> np.ndarray:
    """One dimension per word, L2-normalised, like a real sentence encoder."""
    vectors = np.array(
        [[t.lower().count(w) for w in WORDS] for t in texts], dtype=float
    )
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / np.where(norms == 0, 1, norms)


def chunk(chunk_id: str, text: str) -> dict:
    return {"id": chunk_id, "text": text}


def test_dense_ranks_chunks_by_similarity_to_the_question():
    chunks = [
        chunk("rast", "Rast efter fyra timmar."),
        chunk("dörr", "Dörr och dörr vid brand."),
        chunk("ramp", "Ramp med lutning."),
    ]
    retrieve = dense(chunks, encode=fake_encode)
    assert retrieve("Hur ska en dörr fungera?")[0] == "dörr"
    assert retrieve("Hur brant får en ramp vara?")[0] == "ramp"


def test_dense_returns_at_most_top_k_ids():
    chunks = [chunk(f"c{i}", "brand " * (i + 1)) for i in range(TOP_K + 5)]
    ranked = dense(chunks, encode=fake_encode)("brand")
    assert len(ranked) == TOP_K
    assert len(set(ranked)) == TOP_K


def test_dense_encodes_the_corpus_once_not_per_question():
    calls: list[int] = []

    def counting_encode(texts: list[str]) -> np.ndarray:
        calls.append(len(texts))
        return fake_encode(texts)

    retrieve = dense([chunk("a", "brand"), chunk("b", "ramp")], encode=counting_encode)
    retrieve("brand")
    retrieve("ramp")
    assert calls == [2, 1, 1]
