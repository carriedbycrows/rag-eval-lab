"""Scoring retrieval configurations: hit@5 and MRR@10 over the eval set."""

import json

import pytest

from rag_eval_lab.eval import (
    format_table,
    hit_at,
    load_questions,
    reciprocal_rank,
    score,
    stub,
)


def test_hit_at_k_counts_any_expected_chunk_in_the_top_k():
    assert hit_at(["a", "b", "c"], ["c"], k=3) == 1.0
    assert hit_at(["a", "b", "c"], ["c"], k=2) == 0.0
    assert hit_at(["a", "b"], ["x", "b"], k=5) == 1.0
    assert hit_at([], ["a"], k=5) == 0.0


def test_reciprocal_rank_uses_the_first_expected_chunk_found():
    assert reciprocal_rank(["a", "b", "c"], ["a"], k=10) == 1.0
    assert reciprocal_rank(["a", "b", "c"], ["c", "b"], k=10) == 0.5
    assert reciprocal_rank(["a", "b", "c"], ["x"], k=10) == 0.0


def test_reciprocal_rank_ignores_hits_below_k():
    ranked = [f"c{i}" for i in range(20)]
    assert reciprocal_rank(ranked, ["c9"], k=10) == pytest.approx(0.1)
    assert reciprocal_rank(ranked, ["c10"], k=10) == 0.0


def test_score_averages_over_questions():
    questions = [
        {"question": "q1", "expected": ["a"]},
        {"question": "q2", "expected": ["z"]},
    ]
    retriever = {"q1": ["b", "a"], "q2": ["b", "c"]}.__getitem__
    assert score(retriever, questions) == {"hit@5": 0.5, "mrr@10": 0.25}


def test_stub_retriever_scores_zero():
    questions = [{"question": "Vad är krisstöd?", "expected": ["a"]}]
    assert score(stub([]), questions) == {"hit@5": 0.0, "mrr@10": 0.0}


def test_questions_naming_an_unknown_chunk_fail_loudly(tmp_path):
    path = tmp_path / "questions.jsonl"
    path.write_text(
        json.dumps({"id": "q01", "question": "x", "expected": ["a", "gone"]}) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="q01.*gone"):
        load_questions(path, chunk_ids={"a"})


def test_question_without_expected_chunks_fails_loudly(tmp_path):
    path = tmp_path / "questions.jsonl"
    path.write_text(
        json.dumps({"id": "q01", "question": "x", "expected": []}) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="q01"):
        load_questions(path, chunk_ids={"a"})


def test_table_is_markdown_with_three_decimals():
    table = format_table([("Dense", {"hit@5": 0.5, "mrr@10": 1 / 3})])
    assert table.splitlines() == [
        "| Configuration | hit@5 | MRR@10 |",
        "| --- | --- | --- |",
        "| Dense | 0.500 | 0.333 |",
    ]
