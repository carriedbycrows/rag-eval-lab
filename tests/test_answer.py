"""Writing and grading answers with Claude, tested against a fake client (no API calls)."""

import json
from types import SimpleNamespace

import anthropic
import httpx2
import pytest

from rag_eval_lab.answer import (
    MODEL,
    Usage,
    answer_prompt,
    ask_claude,
    format_table,
    run_question,
    says_dont_know,
    summarise,
)

CHUNKS = {
    "a:1§": {"id": "a:1§", "text": "Arbetsgivaren ska följa upp arbetet varje år."},
    "a:2§": {"id": "a:2§", "text": "Brister ska skrivas ned i en handlingsplan."},
}


def reply(text, stop_reason="end_turn", input_tokens=100, output_tokens=10):
    return SimpleNamespace(
        content=[
            SimpleNamespace(type="thinking", thinking=""),
            SimpleNamespace(type="text", text=text),
        ],
        stop_reason=stop_reason,
        usage=SimpleNamespace(input_tokens=input_tokens, output_tokens=output_tokens),
    )


class FakeClient:
    """Answers each create() call with the next scripted reply and records the call."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        return self.replies.pop(0)


def verdict(v="correct", grounded=True):
    return reply(json.dumps({"verdict": v, "grounded": grounded, "reason": "ok"}))


def test_prompt_gives_each_paragraph_with_its_id_and_the_question():
    prompt = answer_prompt("Hur ofta?", [CHUNKS["a:1§"], CHUNKS["a:2§"]])
    assert "[a:1§]\nArbetsgivaren ska följa upp arbetet varje år." in prompt
    assert "[a:2§]" in prompt
    assert prompt.rstrip().endswith("Hur ofta?")


def test_ask_claude_returns_the_text_and_counts_tokens():
    client = FakeClient(reply("Varje år [a:1§].", input_tokens=200, output_tokens=50))
    usage = Usage()
    assert ask_claude(client, "system", "prompt", usage) == "Varje år [a:1§]."
    assert (usage.input_tokens, usage.output_tokens) == (200, 50)
    call = client.calls[0]
    assert call["model"] == MODEL
    assert call["fallbacks"] == "default"


def test_ask_claude_fails_loudly_on_a_refusal_or_a_cut_off_answer():
    for stop in ("refusal", "max_tokens"):
        with pytest.raises(RuntimeError, match=stop):
            ask_claude(FakeClient(reply("", stop_reason=stop)), "s", "p", Usage())


def test_dont_know_is_recognised_with_or_without_full_stop():
    assert says_dont_know("Jag vet inte.")
    assert says_dont_know("  jag vet inte")
    assert not says_dont_know("Det står inte uttryckligen, men arbetsgivaren ska ...")


def test_answerable_question_is_answered_from_the_top_five_then_judged():
    q = {
        "id": "q1",
        "question": "Hur ofta?",
        "expected": ["a:1§"],
        "evidence": "varje år",
    }
    client = FakeClient(reply("Varje år [a:1§]."), verdict("correct", True))
    row, usage = run_question(client, q, ["a:2§", "a:1§"], CHUNKS)
    assert row["verdict"] == "correct" and row["grounded"] is True
    assert row["given"] == ["a:2§", "a:1§"]
    judge_prompt = client.calls[1]["messages"][0]["content"]
    assert "varje år" in judge_prompt and "Varje år [a:1§]." in judge_prompt
    assert usage.input_tokens == 200


def test_dont_know_on_an_answerable_question_is_wrong_without_a_judge_call():
    q = {"id": "q1", "question": "Hur ofta?", "expected": ["a:1§"], "evidence": "x"}
    client = FakeClient(reply("Jag vet inte."))
    row, _ = run_question(client, q, ["a:2§"], CHUNKS)
    assert row["verdict"] == "wrong" and row["grounded"] is None
    assert len(client.calls) == 1


def test_unanswerable_question_is_correct_only_when_it_says_dont_know():
    u = {"id": "u1", "question": "Hur steker man lök?"}
    row, _ = run_question(FakeClient(reply("Jag vet inte.")), u, ["a:1§"], CHUNKS)
    assert row["verdict"] == "correct"
    row, _ = run_question(FakeClient(reply("Stek i tio minuter.")), u, ["a:1§"], CHUNKS)
    assert row["verdict"] == "wrong"


def test_failed_call_becomes_an_error_row_and_keeps_the_tokens_spent():
    q = {"id": "q1", "question": "Hur ofta?", "expected": ["a:1§"], "evidence": "x"}
    client = FakeClient(reply("Varje år [a:1§]."), reply("", stop_reason="refusal"))
    row, usage = run_question(client, q, ["a:1§"], CHUNKS)
    assert row["verdict"] == "error"
    assert "refusal" in row["reason"]
    assert row["answer"] == "Varje år [a:1§]."
    assert usage.input_tokens == 200


def test_rows_say_whether_the_question_has_an_answer_in_the_corpus():
    q = {"id": "q1", "question": "Hur ofta?", "expected": ["a:1§"], "evidence": "x"}
    u = {"id": "u1", "question": "Hur steker man lök?"}
    row, _ = run_question(FakeClient(reply("Jag vet inte.")), q, ["a:1§"], CHUNKS)
    assert row["answerable"] is True
    row, _ = run_question(FakeClient(reply("Jag vet inte.")), u, ["a:1§"], CHUNKS)
    assert row["answerable"] is False


def test_summary_separates_answerable_from_unanswerable_questions():
    rows = [
        {"answerable": True, "verdict": "correct", "grounded": True},
        {"answerable": True, "verdict": "partly", "grounded": False},
        {"answerable": True, "verdict": "wrong", "grounded": None},
        {"answerable": True, "verdict": "error", "grounded": None},
        {"answerable": False, "verdict": "correct", "grounded": None},
        {"answerable": False, "verdict": "wrong", "grounded": None},
        {"answerable": False, "verdict": "error", "grounded": None},
    ]
    assert summarise(rows) == {
        "correct": 1,
        "partly": 1,
        "wrong": 1,
        "answerable": 4,
        "grounded": 1,
        "judged": 2,
        "dont_know_ok": 1,
        "unanswerable": 3,
        "errors": 2,
    }


def test_table_shows_counts_per_search():
    s = {
        "correct": 20,
        "partly": 5,
        "wrong": 5,
        "answerable": 30,
        "grounded": 24,
        "judged": 25,
        "dont_know_ok": 3,
        "unanswerable": 4,
        "errors": 1,
    }
    assert format_table([("BM25", s)]).splitlines()[2] == (
        "| BM25 | 20/30 | 5/30 | 5/30 | 24/25 | 3/4 | 1 |"
    )


def test_cost_uses_opus_prices_per_million_tokens():
    usage = Usage(input_tokens=1_000_000, output_tokens=100_000)
    assert usage.cost() == pytest.approx(4.00 + 2.00)


def test_api_failure_and_bad_grader_json_also_become_error_rows():
    q = {"id": "q1", "question": "Hur ofta?", "expected": ["a:1§"], "evidence": "x"}

    class DownClient(FakeClient):
        def _create(self, **kwargs):
            raise anthropic.APIConnectionError(
                request=httpx2.Request("POST", "https://api.anthropic.com")
            )

    row, _ = run_question(DownClient(), q, ["a:1§"], CHUNKS)
    assert row["verdict"] == "error" and "APIConnectionError" in row["reason"]

    client = FakeClient(reply("Varje år [a:1§]."), reply("inte json"))
    row, _ = run_question(client, q, ["a:1§"], CHUNKS)
    assert row["verdict"] == "error" and "JSONDecodeError" in row["reason"]
