"""Scoring retrieval configurations: hit@5 and MRR@10 over the eval set."""

import json

import pytest

from rag_eval_lab.eval import (
    bootstrap_interval,
    format_table,
    hit_at,
    hits_by_kind,
    judge,
    load_questions,
    reciprocal_rank,
    score,
    stub,
    summarize,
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


def test_judge_gives_one_hit_and_reciprocal_rank_per_question():
    questions = [
        {"question": "q1", "expected": ["a"]},
        {"question": "q2", "expected": ["z"]},
    ]
    retriever = {"q1": ["b", "a"], "q2": ["b", "c"]}.__getitem__
    assert judge(retriever, questions) == [(1.0, 0.5), (0.0, 0.0)]


def test_hits_by_kind_counts_hits_and_questions_per_kind():
    questions = [
        {"kind": "paraphrase"},
        {"kind": "exact"},
        {"kind": "paraphrase"},
    ]
    by_kind = hits_by_kind([0.0, 1.0, 1.0], questions)
    assert by_kind == {"exact": (1, 1), "paraphrase": (1, 2)}
    assert list(by_kind) == ["exact", "paraphrase"]


def test_bootstrap_interval_has_no_width_when_every_question_agrees():
    assert bootstrap_interval([1.0] * 30) == (1.0, 1.0)
    assert bootstrap_interval([0.0] * 30) == (0.0, 0.0)


def test_bootstrap_interval_surrounds_the_mean_and_repeats_exactly():
    hits = [1.0] * 27 + [0.0] * 3
    low, high = bootstrap_interval(hits)
    assert 0.7 < low < 0.9 < high <= 1.0
    assert bootstrap_interval(hits) == (low, high)


def test_bootstrap_interval_depends_on_the_seed_only_through_the_draws():
    hits = [0.1 * i for i in range(30)]
    assert bootstrap_interval(hits, seed=0) == bootstrap_interval(hits, seed=0)
    assert bootstrap_interval(hits, seed=0) != bootstrap_interval(hits, seed=1)


def test_summarize_carries_counts_kinds_interval_and_mrr_to_the_table():
    questions = [{"kind": "exact"}, {"kind": "paraphrase"}, {"kind": "paraphrase"}]
    judged = [(1.0, 1.0), (0.0, 0.0), (1.0, 0.5)]
    summary = summarize(judged, questions)
    assert summary["hits"] == 2
    assert summary["n"] == 3
    assert summary["kinds"] == {"exact": (1, 1), "paraphrase": (1, 2)}
    assert summary["interval"] == bootstrap_interval([1.0, 0.0, 1.0])
    assert summary["mrr@10"] == pytest.approx(0.5)


def test_bootstrap_interval_narrows_with_more_questions():
    low30, high30 = bootstrap_interval([1.0] * 27 + [0.0] * 3)
    low300, high300 = bootstrap_interval([1.0] * 270 + [0.0] * 30)
    assert high300 - low300 < high30 - low30


def test_table_shows_counts_interval_and_each_kind():
    row = {
        "hits": 27,
        "n": 30,
        "interval": (0.8, 1.0),
        "kinds": {"exact": (12, 12), "paraphrase": (15, 18)},
        "mrr@10": 1 / 3,
    }
    assert format_table([("Dense", row)]).splitlines() == [
        "| Configuration | hit@5 | 95% interval | exact | paraphrase | MRR@10 |",
        "| --- | --- | --- | --- | --- | --- |",
        "| Dense | 27/30 (0.900) | 0.80 to 1.00 | 12/12 | 15/18 | 0.333 |",
    ]
