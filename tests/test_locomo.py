"""Scoring retrieval on LoCoMo-10 by HebbMesh's own protocol, on a tiny LoCoMo-shaped fixture."""

import json

import pytest

from rag_eval_lab.locomo import (
    evidence_ids,
    format_table,
    load_locomo,
    recall_at,
    score_dataset,
)

CONVERSATION = {
    "sample_id": "conv-1",
    "conversation": {
        "speaker_a": "Ana",
        "speaker_b": "Bo",
        "session_1_date_time": "1:56 pm on 8 May, 2023",
        "session_1": [
            {"speaker": "Ana", "dia_id": "D1:1", "text": "I  went\nhiking  today."},
            {
                "speaker": "Bo",
                "dia_id": "D1:2",
                "text": "Nice!",
                "blip_caption": "a photo of  a dog",
            },
        ],
        "session_2_date_time": "",
        "session_2": [{"speaker": "Ana", "dia_id": "d2:1", "text": "My dog is Rex."}],
    },
    "qa": [
        {"question": "Where did Ana go?", "evidence": ["D1:1"], "category": 4},
        {"question": "Dog name?", "evidence": ["D1:2; D2:1"], "category": 1},
        {"question": "No evidence", "evidence": [], "category": 3},
        {"question": "Adversarial", "evidence": ["D1:1"], "category": 5},
    ],
}


@pytest.fixture
def locomo_path(tmp_path):
    path = tmp_path / "locomo10.json"
    path.write_text(json.dumps([CONVERSATION]), encoding="utf-8")
    return path


def test_each_turn_is_a_chunk_written_the_way_hebbmesh_writes_it(locomo_path):
    [(chunks, _)] = load_locomo(locomo_path)
    assert chunks == [
        {
            "id": "D1:1",
            "doc": "S1",
            "text": "(1:56 pm on 8 May, 2023) Ana: I went hiking today.",
        },
        {
            "id": "D1:2",
            "doc": "S1",
            "text": "(1:56 pm on 8 May, 2023) Bo: Nice! [image: a photo of a dog]",
        },
        {"id": "D2:1", "doc": "S2", "text": "Ana: My dog is Rex."},
    ]


def test_questions_without_evidence_are_left_out_and_categories_kept(locomo_path):
    [(_, questions)] = load_locomo(locomo_path)
    assert [(q["question"], q["expected"], q["category"]) for q in questions] == [
        ("Where did Ana go?", ["D1:1"], 4),
        ("Dog name?", ["D1:2", "D2:1"], 1),
        ("Adversarial", ["D1:1"], 5),
    ]


def test_evidence_ids_are_found_in_messy_entries():
    assert evidence_ids(["D8:6; D9:17", "D", "d1:2 D3:4"]) == {
        "D8:6",
        "D9:17",
        "D1:2",
        "D3:4",
    }
    assert evidence_ids([]) == set()


def test_recall_is_the_share_of_evidence_turns_in_the_top_k():
    assert recall_at(["a", "b", "c"], ["a", "c"], k=2) == 0.5
    assert recall_at(["a", "b", "c"], ["a", "c"], k=3) == 1.0
    assert recall_at([], ["a"], k=5) == 0.0


def test_each_conversation_gets_its_own_retriever_and_scores_by_category(locomo_path):
    built = []

    def build(chunks):
        built.append([c["id"] for c in chunks])
        answers = {"Where did Ana go?": ["D1:1"], "Dog name?": ["D2:1", "D1:1"]}
        return lambda question: answers.get(question, [])

    scores = score_dataset(build, load_locomo(locomo_path))
    assert built == [["D1:1", "D1:2", "D2:1"]]
    assert scores["All"] == {
        "n": 3,
        "hit@5": 2 / 3,
        "recall@5": 1.5 / 3,
        "mrr@10": 2 / 3,
    }
    assert scores["Multi-hop"]["recall@5"] == 0.5
    assert scores["Adversarial"]["hit@5"] == 0.0


def test_table_shows_overall_scores_then_hit_at_5_per_category():
    s = {"n": 2, "hit@5": 0.5, "recall@5": 0.25, "mrr@10": 0.5}
    scores = {
        "All": s,
        "Multi-hop": s,
        "Temporal": s,
        "Open-domain": s,
        "Single-hop": s,
        "Adversarial": s,
    }
    lines = format_table([("BM25", scores)]).splitlines()
    assert lines[0] == (
        "| Configuration | hit@5 | recall@5 | MRR@10 | Multi-hop | Temporal "
        "| Open-domain | Single-hop | Adversarial |"
    )
    assert (
        lines[2]
        == "| BM25 | 0.500 | 0.250 | 0.500 | 0.500 | 0.500 | 0.500 | 0.500 | 0.500 |"
    )


SECOND_CONVERSATION = {
    "sample_id": "conv-2",
    "conversation": {
        "session_1_date_time": "",
        "session_1": [{"speaker": "Cy", "dia_id": "D1:1", "text": "I sold my car."}],
        "session_10_date_time": "",
        "session_10": [{"speaker": "Cy", "dia_id": "D10:1", "text": "Bought a bike."}],
        "session_2_date_time": "",
        "session_2": [{"speaker": "Di", "dia_id": "D2:1", "text": "Why?"}],
    },
    "qa": [{"question": "What did Cy sell?", "evidence": ["D1:1"], "category": 4}],
}


@pytest.fixture
def two_conversations_path(tmp_path):
    path = tmp_path / "locomo10.json"
    path.write_text(json.dumps([CONVERSATION, SECOND_CONVERSATION]), encoding="utf-8")
    return path


def test_sessions_are_in_number_order_so_session_10_comes_after_session_2(
    two_conversations_path,
):
    _, (chunks, _) = load_locomo(two_conversations_path)
    assert [c["id"] for c in chunks] == ["D1:1", "D2:1", "D10:1"]


def test_a_question_searches_only_its_own_conversation(two_conversations_path):
    # Both conversations have a turn D1:1; each question may only see its own.
    built = []

    def build(chunks):
        texts = {c["id"]: c["text"] for c in chunks}
        built.append(texts)
        return lambda question: [
            i for i, t in texts.items() if "car" in t or "hiking" in t
        ]

    scores = score_dataset(build, load_locomo(two_conversations_path))
    assert len(built) == 2
    assert built[0]["D1:1"].endswith("Ana: I went hiking today.")
    assert built[1]["D1:1"] == "Cy: I sold my car."
    assert scores["All"]["n"] == 4
    assert scores["Single-hop"]["hit@5"] == 1.0
