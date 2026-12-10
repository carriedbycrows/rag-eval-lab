"""Score each retrieval configuration on the eval set: hit@5 and MRR@10.

A configuration is built once from the chunks and returns a retriever: a
function from a question to chunk ids, best first.
"""

import json
from collections.abc import Callable
from pathlib import Path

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


def score(retriever: Retriever, questions: list[dict]) -> dict[str, float]:
    hits = mrr = 0.0
    for q in questions:
        ranked = retriever(q["question"])
        hits += hit_at(ranked, q["expected"], k=5)
        mrr += reciprocal_rank(ranked, q["expected"], k=10)
    return {"hit@5": hits / len(questions), "mrr@10": mrr / len(questions)}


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


def format_table(rows: list[tuple[str, dict[str, float]]]) -> str:
    lines = ["| Configuration | hit@5 | MRR@10 |", "| --- | --- | --- |"]
    for name, s in rows:
        lines.append(f"| {name} | {s['hit@5']:.3f} | {s['mrr@10']:.3f} |")
    return "\n".join(lines)


def main() -> None:
    chunks = load_jsonl(CHUNKS_PATH)
    questions = load_questions(QUESTIONS_PATH, {c["id"] for c in chunks})
    print(f"{len(questions)} questions, {len(chunks)} chunks\n")
    rows = [(name, score(build(chunks), questions)) for name, build in CONFIGS.items()]
    print(format_table(rows))
