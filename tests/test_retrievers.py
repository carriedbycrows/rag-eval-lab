"""Retrieval configurations, tested with a tiny fake encoder (no model download)."""

import numpy as np

from rag_eval_lab import retrievers
from rag_eval_lab.retrievers import (
    RERANK_DEPTH,
    TOP_K,
    bm25,
    dense,
    hybrid,
    reranked_hybrid,
    rrf,
    tokenize,
)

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


def test_dense_can_rank_every_chunk_for_fusion():
    chunks = [chunk(f"c{i}", "brand " * (i + 1)) for i in range(TOP_K + 5)]
    assert (
        len(dense(chunks, encode=fake_encode, depth=len(chunks))("brand")) == TOP_K + 5
    )


def test_tokenize_keeps_swedish_words_and_regulation_numbers():
    assert tokenize("AFS 2023:3, 8 kap. 2 §. Åtgärder för Rökfria rum") == [
        "afs",
        "2023:3",
        "8",
        "kap",
        "2",
        "åtgärder",
        "för",
        "rökfria",
        "rum",
    ]


def test_bm25_weights_a_rare_term_above_a_repeated_common_one():
    # Without IDF, three matches of a common word would beat one rare match.
    chunks = [
        chunk("rare", "jourrum x y z"),
        chunk("repeated", "arbetsgivaren arbetsgivaren arbetsgivaren w"),
        *(chunk(f"filler{i}", "arbetsgivaren p q r") for i in range(3)),
    ]
    assert bm25(chunks)("arbetsgivaren jourrum")[0] == "rare"


def test_bm25_tells_regulations_apart_by_number():
    chunks = [
        chunk("a2", "AFS 2023:2, 8 kap. 1 §. Allmänt om minderåriga"),
        chunk("a3", "AFS 2023:3, 8 kap. 2 §. Identifiera och bedöma risker"),
    ]
    assert bm25(chunks)("Vad gäller enligt AFS 2023:3 8 kap. 2 §?")[0] == "a3"


def test_bm25_returns_at_most_top_k_ids():
    chunks = [chunk(f"c{i}", f"brand {i}") for i in range(TOP_K + 5)]
    assert len(bm25(chunks)("brand")) == TOP_K


def test_rrf_sums_reciprocal_ranks_across_lists():
    # b: 1/(60+2) + 1/(60+1) beats a: 1/(60+1) and c: 1/(60+2)
    assert rrf([["a", "b"], ["b", "c"]], k=60) == ["b", "a", "c"]


def test_rrf_ranks_a_first_place_above_a_second_place():
    assert rrf([["a", "b"], ["c", "d"]], k=60) == ["a", "c", "b", "d"]


def test_hybrid_surfaces_a_chunk_only_bm25_finds():
    chunks = [
        chunk("dense-only", "brand brand brand"),
        chunk("neither", "rast"),  # ahead of bm25-only, so dense alone ranks it 2nd
        chunk("bm25-only", "AFS 2023:3 nödsignal"),
    ]
    ranked = hybrid(chunks, encode=fake_encode)("brand nödsignal 2023:3")
    assert set(ranked[:2]) == {"dense-only", "bm25-only"}


def test_hybrid_returns_at_most_top_k_ids():
    chunks = [chunk(f"c{i}", "brand " * (i + 1)) for i in range(TOP_K + 5)]
    assert len(hybrid(chunks, encode=fake_encode)("brand")) == TOP_K


def test_bm25_prefers_the_shorter_chunk_when_term_counts_tie():
    # "long" is listed first, so a tie would pick it.
    chunks = [
        chunk("long", "jourrum " + "text " * 30),
        chunk("short", "jourrum text"),
    ]
    assert bm25(chunks)("jourrum")[0] == "short"


def test_bm25_ranks_only_chunks_that_share_a_term_with_the_question():
    chunks = [chunk("a", "rast"), chunk("b", "jourrum"), chunk("c", "ramp")]
    assert bm25(chunks, depth=3)("jourrum") == ["b"]


def test_hybrid_fuses_every_chunk_from_both_rankings(monkeypatch):
    # Fusing only each list's top 10 changes the reported result, so pin it.
    depths = {}

    def fake_dense(chunks, encode=None, depth=TOP_K):
        depths["dense"] = depth
        return lambda question: []

    def fake_bm25(chunks, depth=TOP_K):
        depths["bm25"] = depth
        return lambda question: []

    monkeypatch.setattr(retrievers, "dense", fake_dense)
    monkeypatch.setattr(retrievers, "bm25", fake_bm25)
    chunks = [chunk(f"c{i}", "x") for i in range(TOP_K + 5)]
    retrievers.hybrid(chunks, encode=fake_encode)
    assert depths == {"dense": TOP_K + 5, "bm25": TOP_K + 5}


def fake_rerank(question: str, texts: list[str]) -> np.ndarray:
    """Scores a text by how often it says "nödsignal": a stand-in cross-encoder."""
    return np.array([t.count("nödsignal") for t in texts], dtype=float)


def test_hybrid_can_return_more_candidates_for_reranking():
    chunks = [chunk(f"c{i}", "brand " * (i + 1)) for i in range(TOP_K + 5)]
    assert (
        len(hybrid(chunks, encode=fake_encode, depth=TOP_K + 5)("brand")) == TOP_K + 5
    )


def test_reranker_reorders_hybrid_candidates_by_its_own_score():
    chunks = [chunk(f"c{i}", "brand " * (20 - i)) for i in range(TOP_K)]
    chunks.append(chunk("best", "brand nödsignal nödsignal"))  # hybrid ranks it low
    ranked = reranked_hybrid(chunks, encode=fake_encode, rerank=fake_rerank)("brand")
    assert ranked[0] == "best"
    assert len(ranked) == TOP_K


def test_reranker_only_sees_the_top_hybrid_candidates():
    seen: list[int] = []

    def counting_rerank(question: str, texts: list[str]) -> np.ndarray:
        seen.append(len(texts))
        return fake_rerank(question, texts)

    chunks = [
        chunk(f"c{i}", "brand " * (RERANK_DEPTH + 20 - i))
        for i in range(RERANK_DEPTH + 20)
    ]
    chunks.append(
        chunk("unseen", "nödsignal")
    )  # neither dense nor BM25 match "brand" here
    ranked = reranked_hybrid(chunks, encode=fake_encode, rerank=counting_rerank)(
        "brand"
    )
    assert seen == [RERANK_DEPTH]
    assert "unseen" not in ranked
