"""Score each retrieval configuration on the eval set: hit@5 and MRR@10.

hit@5 is also shown per kind of question and with a bootstrap 95% interval,
so a difference of a question or two isn't read as a finding.

A configuration is built once from the chunks and returns a retriever: a
function from a question to chunk ids, best first.
"""

import json
from collections.abc import Callable
from pathlib import Path

import numpy as np

from rag_eval_lab.retrievers import (
    Retriever,
    bm25,
    dense,
    hebbmesh,
    hybrid,
    reranked_hybrid,
)

CHUNKS_PATH = Path("data/chunks.jsonl")
QUESTIONS_PATH = Path("eval/questions.jsonl")

Config = Callable[[list[dict]], Retriever]


def load_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_questions(path: Path, chunk_ids: set[str]) -> list[dict]:
    """Load the eval set, failing on any question the corpus can't answer."""
    questions = load_jsonl(path)
    for q in questions:
        unknown = [e for e in q["expected"] if e not in chunk_ids]
        if not q["expected"] or unknown:
            raise ValueError(
                f"{q['id']}: expected chunk ids missing or unknown: {unknown}"
            )
    return questions


def hit_at(ranked: list[str], expected: list[str], k: int) -> float:
    return 1.0 if set(ranked[:k]) & set(expected) else 0.0


def reciprocal_rank(ranked: list[str], expected: list[str], k: int) -> float:
    for rank, chunk_id in enumerate(ranked[:k], start=1):
        if chunk_id in expected:
            return 1.0 / rank
    return 0.0


def judge(retriever: Retriever, questions: list[dict]) -> list[tuple[float, float]]:
    """One (hit@5, reciprocal rank@10) pair per question, in order."""
    judged = []
    for q in questions:
        ranked = retriever(q["question"])
        judged.append(
            (
                hit_at(ranked, q["expected"], k=5),
                reciprocal_rank(ranked, q["expected"], k=10),
            )
        )
    return judged


def score(retriever: Retriever, questions: list[dict]) -> dict[str, float]:
    judged = judge(retriever, questions)
    return {
        "hit@5": sum(h for h, _ in judged) / len(judged),
        "mrr@10": sum(r for _, r in judged) / len(judged),
    }


def hits_by_kind(
    hits: list[float], questions: list[dict]
) -> dict[str, tuple[int, int]]:
    """(hits, questions) for each kind of question, kinds in alphabetical order."""
    kinds: dict[str, tuple[int, int]] = {}
    for hit, q in zip(hits, questions, strict=True):
        found, total = kinds.get(q["kind"], (0, 0))
        kinds[q["kind"]] = (found + int(hit), total + 1)
    return dict(sorted(kinds.items()))


def bootstrap_interval(
    hits: list[float], resamples: int = 10_000, seed: int = 0
) -> tuple[float, float]:
    """95% interval for the mean: redraw the questions with replacement.

    The seed is fixed so the same hits always give the same interval.
    """
    values = np.array(hits)
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, len(values), size=(resamples, len(values)))
    low, high = np.percentile(values[draws].mean(axis=1), [2.5, 97.5])
    return float(low), float(high)


def summarize(judged: list[tuple[float, float]], questions: list[dict]) -> dict:
    hits = [h for h, _ in judged]
    return {
        "hits": int(sum(hits)),
        "n": len(hits),
        "interval": bootstrap_interval(hits),
        "kinds": hits_by_kind(hits, questions),
        "mrr@10": sum(r for _, r in judged) / len(judged),
    }


def stub(chunks: list[dict]) -> Retriever:
    """Retrieves nothing: the floor every real configuration must beat (scores 0)."""
    return lambda question: []


CONFIGS: dict[str, Config] = {
    "0. BM25 only (baseline)": bm25,
    "1. Dense (bge-m3)": dense,
    "2. Hybrid (BM25 + dense, RRF)": hybrid,
    "3. Hybrid + reranker (bge-reranker-v2-m3)": reranked_hybrid,
    "4. HebbMesh v1.7.0 (no model)": hebbmesh,
}


def format_table(rows: list[tuple[str, dict]]) -> str:
    kinds = list(rows[0][1]["kinds"])
    head = ["Configuration", "hit@5", "95% interval", *kinds, "MRR@10"]
    lines = ["| " + " | ".join(head) + " |", "|" + " --- |" * len(head)]
    for name, s in rows:
        low, high = s["interval"]
        cells = [
            name,
            f"{s['hits']}/{s['n']} ({s['hits'] / s['n']:.3f})",
            f"{low:.2f} to {high:.2f}",
            *(f"{found}/{total}" for found, total in s["kinds"].values()),
            f"{s['mrr@10']:.3f}",
        ]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main() -> None:
    chunks = load_jsonl(CHUNKS_PATH)
    questions = load_questions(QUESTIONS_PATH, {c["id"] for c in chunks})
    print(f"{len(questions)} questions, {len(chunks)} chunks\n")
    rows = [
        (name, summarize(judge(build(chunks), questions), questions))
        for name, build in CONFIGS.items()
    ]
    print(format_table(rows))
