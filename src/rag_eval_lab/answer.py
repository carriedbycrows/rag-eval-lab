"""Write answers from the retrieved paragraphs with Claude, then grade them (ADR-0003).

For each search configuration, every question gets the top 5 paragraphs and
Claude answers from those alone, citing paragraph ids, or says "Jag vet inte."
A second Claude call grades each answer against the paragraph that really holds
it. Questions in eval/unanswerable.jsonl have no answer in the corpus: the only
correct reply is "Jag vet inte."
"""

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import anthropic

from rag_eval_lab.eval import (
    CHUNKS_PATH,
    QUESTIONS_PATH,
    Config,
    load_jsonl,
    load_questions,
)
from rag_eval_lab.retrievers import Retriever, bm25, reranked_hybrid

MODEL = "claude-opus-5-5"
BETAS = ["server-side-fallback-2026-07-01"]
EFFORT = "medium"
TOP_N = 5
WORKERS = 8  # parallel API calls; the SDK retries rate limits itself
# shortcut: list prices for Opus 5.5 checked 2026-12-11; a fallback model may bill
# differently, so the printed cost is an estimate (the Console has the real bill)
PRICE_PER_MTOK = {"input": 4.00, "output": 20.00}

UNANSWERABLE_PATH = Path("eval/unanswerable.jsonl")
ANSWERS_PATH = Path("data/answers.jsonl")

ANSWER_SYSTEM = """Du svarar på frågor om svenska arbetsmiljöföreskrifter (AFS).
Svara bara utifrån de stycken du får, aldrig från egen kunskap.
Ange efter varje påstående id:t för stycket det kommer från, inom hakparentes, \
till exempel [afs-2023-1:14§].
Om styckena inte innehåller svaret, svara exakt: Jag vet inte.
Svara kort, på svenska."""

JUDGE_SYSTEM = """You grade answers written by a retrieval system about Swedish \
work-environment regulations. Judge only from the texts you are given, never \
from your own knowledge.
- verdict: "correct" if the answer gives what the reference paragraphs say \
answers the question; "partly" if it gets some of it or adds a wrong claim; \
"wrong" if it misses the answer or contradicts it.
- grounded: true only if every claim in the answer is supported by the \
paragraphs the answering system was given (not the reference)."""

JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["correct", "partly", "wrong"]},
        "grounded": {"type": "boolean"},
        "reason": {"type": "string"},
    },
    "required": ["verdict", "grounded", "reason"],
    "additionalProperties": False,
}

CONFIGS: dict[str, Config] = {
    "0. BM25 only": bm25,
    "3. Hybrid + reranker": reranked_hybrid,
}


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0

    def add(self, other: "Usage") -> None:
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens

    def cost(self) -> float:
        return (
            self.input_tokens * PRICE_PER_MTOK["input"]
            + self.output_tokens * PRICE_PER_MTOK["output"]
        ) / 1_000_000


def passages(chunks: list[dict]) -> str:
    return "\n\n".join(f"[{c['id']}]\n{c['text']}" for c in chunks)


def answer_prompt(question: str, chunks: list[dict]) -> str:
    return f"Stycken:\n\n{passages(chunks)}\n\nFråga: {question}\n"


def ask_claude(
    client: Any, system: str, prompt: str, usage: Usage, schema: dict | None = None
) -> str:
    """One Claude call; returns its text. Fails loudly rather than score a broken reply."""
    output_config: dict[str, Any] = {"effort": EFFORT}
    if schema:
        output_config["format"] = {"type": "json_schema", "schema": schema}
    response = client.beta.messages.create(
        model=MODEL,
        max_tokens=16000,
        betas=BETAS,
        fallbacks="default",
        system=system,
        messages=[{"role": "user", "content": prompt}],
        output_config=output_config,
        timeout=300,
    )
    usage.add(Usage(response.usage.input_tokens, response.usage.output_tokens))
    if response.stop_reason in ("refusal", "max_tokens"):
        raise RuntimeError(f"Claude stopped with {response.stop_reason}")
    return "".join(b.text for b in response.content if b.type == "text")


def says_dont_know(answer: str) -> bool:
    return answer.strip().rstrip(".").lower() == "jag vet inte"


def judge_prompt(q: dict, answer: str, given: list[dict], reference: list[dict]) -> str:
    return (
        f"Question: {q['question']}\n\n"
        f"Reference paragraphs (they hold the answer):\n\n{passages(reference)}\n\n"
        f"Key quote from the reference: {q['evidence']}\n\n"
        f"Paragraphs the answering system was given:\n\n{passages(given)}\n\n"
        f"Answer to grade:\n{answer}\n"
    )


def run_question(
    client: Any, q: dict, given_ids: list[str], chunks_by_id: dict[str, dict]
) -> tuple[dict, Usage]:
    """Answer one question from its retrieved paragraphs and grade the answer."""
    usage = Usage()
    row: dict[str, Any] = {
        "id": q["id"],
        "question": q["question"],
        "answerable": "expected" in q,  # eval/unanswerable.jsonl has no "expected"
        "given": given_ids,
        "answer": "",
        "grounded": None,
        "reason": "",
    }
    # A failed call is recorded, counted and printed, so one bad call can't sink a
    # paid run. A bug in our own code (KeyError and the like) still stops the run.
    try:
        answer_and_grade(client, q, row, chunks_by_id, usage)
    except (anthropic.APIError, RuntimeError, json.JSONDecodeError) as e:
        row["verdict"] = "error"
        row["reason"] = f"{type(e).__name__}: {e}"
    return row, usage


def answer_and_grade(
    client: Any,
    q: dict,
    row: dict[str, Any],
    chunks_by_id: dict[str, dict],
    usage: Usage,
) -> None:
    given = [chunks_by_id[i] for i in row["given"]]
    prompt = answer_prompt(q["question"], given)
    row["answer"] = answer = ask_claude(client, ANSWER_SYSTEM, prompt, usage)
    if not row["answerable"]:  # the only right reply is "Jag vet inte."
        row["verdict"] = "correct" if says_dont_know(answer) else "wrong"
    elif says_dont_know(answer):
        row["verdict"] = "wrong"
    else:
        reference = [chunks_by_id[i] for i in q["expected"]]
        prompt = judge_prompt(q, answer, given, reference)
        row.update(
            json.loads(ask_claude(client, JUDGE_SYSTEM, prompt, usage, JUDGE_SCHEMA))
        )


def summarise(rows: list[dict]) -> dict[str, int]:
    answerable = [r for r in rows if r["answerable"]]
    unanswerable = [r for r in rows if not r["answerable"]]
    judged = [r for r in answerable if r["grounded"] is not None]
    return {
        **{
            v: sum(r["verdict"] == v for r in answerable)
            for v in ("correct", "partly", "wrong")
        },
        "answerable": len(answerable),
        "grounded": sum(r["grounded"] is True for r in judged),
        "judged": len(judged),
        "dont_know_ok": sum(r["verdict"] == "correct" for r in unanswerable),
        "unanswerable": len(unanswerable),
        "errors": sum(r["verdict"] == "error" for r in rows),
    }


def format_table(rows: list[tuple[str, dict[str, int]]]) -> str:
    lines = [
        '| Search | Correct | Partly | Wrong | Grounded | Said "Jag vet inte" when it should | Errors |',
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for name, s in rows:
        n = s["answerable"]
        lines.append(
            f"| {name} | {s['correct']}/{n} | {s['partly']}/{n} | {s['wrong']}/{n} "
            f"| {s['grounded']}/{s['judged']} | {s['dont_know_ok']}/{s['unanswerable']} "
            f"| {s['errors']} |"
        )
    return "\n".join(lines)


def run_config(
    client: Any,
    retriever: Retriever,
    questions: list[dict],
    chunks_by_id: dict[str, dict],
) -> tuple[list[dict], Usage]:
    retrieved = [
        retriever(q["question"])[:TOP_N] for q in questions
    ]  # models aren't shared across threads
    with ThreadPoolExecutor(WORKERS) as pool:
        results = list(
            pool.map(
                lambda qr: run_question(client, qr[0], qr[1], chunks_by_id),
                zip(questions, retrieved),
            )
        )
    usage = Usage()
    for _, u in results:
        usage.add(u)
    return [row for row, _ in results], usage


def main() -> None:

    chunks = load_jsonl(CHUNKS_PATH)
    chunks_by_id = {c["id"]: c for c in chunks}
    questions = load_questions(QUESTIONS_PATH, set(chunks_by_id)) + load_jsonl(
        UNANSWERABLE_PATH
    )
    print(f"{len(questions)} questions, top {TOP_N} paragraphs each, {MODEL}\n")
    client = anthropic.Anthropic()  # credentials: `ant auth login` or ANTHROPIC_API_KEY
    table, total = [], Usage()
    with ANSWERS_PATH.open("w", encoding="utf-8") as out:
        for name, build in CONFIGS.items():
            rows, usage = run_config(client, build(chunks), questions, chunks_by_id)
            total.add(usage)
            table.append((name, summarise(rows)))
            for row in rows:
                out.write(
                    json.dumps({"config": name, **row}, ensure_ascii=False) + "\n"
                )
            print(f"{name}: done, about ${usage.cost():.2f}")
    print("\n" + format_table(table))
    print(
        f"\n{total.input_tokens:,} input and {total.output_tokens:,} output tokens, "
        f"about ${total.cost():.2f}. Answers in {ANSWERS_PATH}."
    )
