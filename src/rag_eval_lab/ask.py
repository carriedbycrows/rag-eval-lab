"""Type a question and see the top paragraphs each retrieval method finds.

`uv run ask` loads the models once (about a minute), then asks for questions
until you press Enter on an empty line. Type an eval question id such as
`q14` to run that question and see where each method puts the right answer.
"""

import re

import numpy as np

from rag_eval_lab.eval import CHUNKS_PATH, QUESTIONS_PATH, load_jsonl
from rag_eval_lab.retrievers import (
    Encoder,
    Retriever,
    bge_m3_encoder,
    bm25,
    dense,
    hybrid,
    reranked_hybrid,
)

SHOW = 5


def resolve(text: str, questions: list[dict]) -> tuple[str, list[str]]:
    """An eval question id gives its question and right answer; anything else is free text."""
    if re.fullmatch(r"q\d+", text.strip().lower()):
        for q in questions:
            if q["id"] == text.strip().lower():
                return q["question"], q["expected"]
    return text, []


def format_results(
    question: str,
    results: dict[str, list[str]],
    headings: dict[str, str],
    expected: list[str] | None = None,
) -> str:
    expected = expected or []
    lines = [f"\nFråga: {question}"]
    for method, ranked in results.items():
        lines.append(f"\n{method}")
        for rank, chunk_id in enumerate(ranked[:SHOW], start=1):
            mark = " ✓" if chunk_id in expected else ""
            lines.append(f"  {rank}. {chunk_id}  {headings[chunk_id]}{mark}")
        if expected and not set(ranked[:SHOW]) & set(expected):
            found = [i for i, c in enumerate(ranked, start=1) if c in expected]
            lines.append(
                f"  (right answer at rank {found[0]})"
                if found
                else "  (right answer not in its top 10)"
            )
    return "\n".join(lines)


def remembering(encode: Encoder) -> Encoder:
    """Embed the same texts only once, although three methods ask for the corpus."""
    seen: dict[tuple[str, ...], np.ndarray] = {}

    def wrapped(texts: list[str]) -> np.ndarray:
        key = tuple(texts)
        if key not in seen:
            seen[key] = encode(texts)
        return seen[key]

    return wrapped


def main() -> None:
    chunks = load_jsonl(CHUNKS_PATH)
    questions = load_jsonl(QUESTIONS_PATH)
    headings = {c["id"]: c["heading"] for c in chunks}
    print("Loading the models and embedding 403 paragraphs (about a minute)...")
    encode = remembering(bge_m3_encoder())
    methods: dict[str, Retriever] = {
        "BM25 (keywords)": bm25(chunks),
        "Dense (meaning)": dense(chunks, encode),
        "Hybrid (BM25 + dense, RRF)": hybrid(chunks, encode),
        "Hybrid + reranker": reranked_hybrid(chunks, encode),
    }
    while True:
        text = input("\nQuestion, or an eval id like q14 (empty line quits): ").strip()
        if not text:
            return
        question, expected = resolve(text, questions)
        results = {name: retrieve(question) for name, retrieve in methods.items()}
        print(format_results(question, results, headings, expected))
