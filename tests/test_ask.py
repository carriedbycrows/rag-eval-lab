"""`uv run ask`: type a question, see the top paragraphs each method finds."""

from rag_eval_lab.ask import format_results, resolve

HEADINGS = {
    "a": "Rast",
    "b": "Jourrum",
    "c": "Ramp",
    "d": "Dörr",
    "e": "Brand",
    "f": "Klimat",
}
QUESTIONS = [
    {"id": "q07", "question": "Hur länge ska anteckningar sparas?", "expected": ["c"]}
]


def test_an_eval_question_id_loads_its_text_and_right_answer():
    assert resolve("q07", QUESTIONS) == ("Hur länge ska anteckningar sparas?", ["c"])
    assert resolve(" Q07 ", QUESTIONS) == ("Hur länge ska anteckningar sparas?", ["c"])


def test_any_other_text_is_a_free_question_without_a_known_answer():
    assert resolve("Hur varmt får det vara?", QUESTIONS) == (
        "Hur varmt får det vara?",
        [],
    )


def test_results_list_the_top_five_per_method_with_headings():
    text = format_results("Fråga?", {"Dense": ["a", "b", "c", "d", "e", "f"]}, HEADINGS)
    assert "1. a  Rast" in text
    assert "5. e  Brand" in text
    assert "f" not in text.replace("Fråga", "")


def test_the_right_answer_is_marked_and_its_rank_shown_when_below_five():
    text = format_results(
        "Fråga?",
        {"Dense": ["c", "a", "b", "d", "e"], "BM25": ["a", "b", "d", "e", "f", "c"]},
        HEADINGS,
        expected=["c"],
    )
    dense_part, bm25_part = text.split("BM25")
    assert "1. c  Ramp ✓" in dense_part
    assert "right answer at rank 6" in bm25_part


def test_a_method_that_misses_the_right_answer_says_so():
    text = format_results("Fråga?", {"BM25": ["a", "b"]}, HEADINGS, expected=["c"])
    assert "right answer not in its top 10" in text
