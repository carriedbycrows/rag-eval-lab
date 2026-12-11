"""Score configurations 0-4 on LoCoMo-10 by HebbMesh's own protocol (ADR-0004).

The protocol is HebbMesh's bench/benchmark_v1.7.mjs: every question with
evidence, in all five categories, searches only its own conversation. Each
dialogue turn is one chunk, written "(date) Speaker: text [image: caption]",
and a question is a hit@5 when any of its evidence turns is in the top 5.
"""

import json
import re
import sys
import time
from pathlib import Path

from rag_eval_lab.eval import CONFIGS, Config, hit_at, reciprocal_rank

LOCOMO_PATH = Path("data/cache/locomo/locomo10.json")  # scripts/fetch-locomo.sh
CATEGORIES = {
    1: "Multi-hop",
    2: "Temporal",
    3: "Open-domain",
    4: "Single-hop",
    5: "Adversarial",
}
EVIDENCE_RE = re.compile(r"D\d+:\d+", re.IGNORECASE)
SESSION_RE = re.compile(r"session_(\d+)")

Conversation = tuple[list[dict], list[dict]]  # chunks, questions


def squash(text: object) -> str:
    return " ".join(str(text).split())


def evidence_ids(evidence: list) -> set[str]:
    """Turn ids in LoCoMo's evidence lists, which hold entries like "D8:6; D9:17"."""
    return {m.upper() for e in evidence for m in EVIDENCE_RE.findall(str(e or ""))}


def turns(conversation: dict) -> list[dict]:
    sessions = sorted(int(m[1]) for k in conversation if (m := SESSION_RE.fullmatch(k)))
    chunks = []
    for n in sessions:
        date = squash(conversation.get(f"session_{n}_date_time", ""))
        for t in conversation[f"session_{n}"]:
            image = (
                f" [image: {squash(t['blip_caption'])}]"
                if t.get("blip_caption")
                else ""
            )
            prefix = f"({date}) " if date else ""
            text = f"{prefix}{squash(t['speaker'])}: {squash(t['text'])}{image}"
            chunks.append(
                {"id": t["dia_id"].strip().upper(), "doc": f"S{n}", "text": text}
            )
    return chunks


def load_locomo(path: Path) -> list[Conversation]:
    dataset = json.loads(path.read_text(encoding="utf-8"))
    conversations = []
    for sample in dataset:
        questions = [
            {
                "question": str(qa["question"]),
                "expected": sorted(ev),
                "category": qa["category"],
            }
            for qa in sample["qa"]
            if (ev := evidence_ids(qa.get("evidence", [])))
        ]
        conversations.append((turns(sample["conversation"]), questions))
    return conversations


def recall_at(ranked: list[str], expected: list[str], k: int) -> float:
    return len(set(ranked[:k]) & set(expected)) / len(expected)


def score_dataset(build: Config, conversations: list[Conversation]) -> dict[str, dict]:
    """hit@5, recall@5 and MRR@10, overall and per category; one retriever per conversation."""
    sums: dict[str, list[float]] = {
        name: [0, 0, 0, 0] for name in ["All", *CATEGORIES.values()]
    }
    for chunks, questions in conversations:
        retrieve = build(chunks)
        for q in questions:
            ranked = retrieve(q["question"])
            row = [
                1,
                hit_at(ranked, q["expected"], 5),
                recall_at(ranked, q["expected"], 5),
                reciprocal_rank(ranked, q["expected"], 10),
            ]
            for name in ("All", CATEGORIES[q["category"]]):
                sums[name] = [a + b for a, b in zip(sums[name], row)]
    return {
        name: {
            "n": int(n),
            "hit@5": h / (n or 1),
            "recall@5": r / (n or 1),
            "mrr@10": m / (n or 1),
        }
        for name, (n, h, r, m) in sums.items()
    }


def format_table(rows: list[tuple[str, dict[str, dict]]]) -> str:
    cats = list(CATEGORIES.values())
    lines = [
        "| Configuration | hit@5 | recall@5 | MRR@10 | " + " | ".join(cats) + " |",
        "| --- " * (4 + len(cats)) + "|",
    ]
    for name, s in rows:
        overall = [s["All"][m] for m in ("hit@5", "recall@5", "mrr@10")]
        cells = [f"{v:.3f}" for v in overall + [s[c]["hit@5"] for c in cats]]
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main() -> None:
    """Usage: uv run locomo [configuration number ...]; all of 0-4 by default."""
    conversations = load_locomo(LOCOMO_PATH)
    chunk_ids = [{c["id"] for c in chunks} for chunks, _ in conversations]
    questions = [q for _, qs in conversations for q in qs]
    missing = sum(
        e not in ids
        for ids, (_, qs) in zip(chunk_ids, conversations)
        for q in qs
        for e in q["expected"]
    )
    print(
        f"{len(conversations)} conversations, {sum(map(len, chunk_ids))} turns, "
        f"{len(questions)} questions; {missing} evidence ids name no turn and can never be found\n"
    )
    wanted = sys.argv[1:]
    rows = []
    for name, build in CONFIGS.items():
        if wanted and name.split(".")[0] not in wanted:
            continue
        start = time.monotonic()
        rows.append((name, score_dataset(build, conversations)))
        print(f"{name}: {time.monotonic() - start:.0f} s", flush=True)
    print("\n" + format_table(rows))
    if rows:
        counts = ", ".join(f"{c} {rows[0][1][c]['n']}" for c in CATEGORIES.values())
        print(f"\nCategory columns are hit@5. Questions per category: {counts}.")
