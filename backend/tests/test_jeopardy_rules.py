import uuid

import pytest
from pydantic import ValidationError

from app.game.jeopardy.layout import draft, propose, topics, toSave
from app.game.jeopardy.rules import Entry, award
from app.game.jeopardy.schemas import Board
from app.quizzes.models import Question, Quiz

ORDER = ["a", "b", "c", "d"]


def entries(**kw):
    # a=(correct, ms)
    return {p: Entry(p, c, ms) for p, (c, ms) in kw.items()}


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@ Punkty @@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


def test_main_right_takes_all_and_rest_is_ignored():
    e = entries(a=(False, 1), b=(True, 5), c=(True, 2))
    assert award(200, 100, "order", ORDER, "b", e) == {"a": 0, "b": 200, "c": 0}


def test_main_wrong_first_good_in_circle_gets_points():
    # glowny c: kolejka d, a, b; d zle (kara), a dobrze (punkty), b zle, ale po nim juz nikt nie traci
    e = entries(a=(True, 9), b=(False, 1), c=(False, 1), d=(False, 2))
    assert award(200, 100, "order", ORDER, "c", e) == {"a": 200, "b": 0, "c": -200, "d": -200}


def test_fastest_order_uses_time():
    e = entries(a=(False, 1), b=(True, 9), c=(True, 3), d=(False, 5))
    assert award(100, 100, "fastest", ORDER, "a", e) == {"a": -100, "b": 0, "c": 100, "d": 0}
    assert award(100, 100, "order", ORDER, "a", e) == {"a": -100, "b": 100, "c": 0, "d": 0}


@pytest.mark.parametrize("pct,lost", [(0, 0), (50, -150), (100, -300)])
def test_penalty_size_and_nobody_right(pct, lost):
    e = entries(a=(False, 1), b=(False, 1))
    assert award(300, pct, "order", ORDER, "a", e) == {"a": lost, "b": lost}


def test_no_answer_costs_nothing_and_question_passes_on():
    e = entries(a=(None, 0), b=(True, 1))
    assert award(100, 100, "order", ORDER, "a", e) == {"a": 0, "b": 100}
    # pominiety glowny nie ma wpisu
    assert award(100, 100, "order", ORDER, "a", entries(b=(False, 1), c=(True, 2))) == {"b": -100, "c": 100}


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@ Plansza @@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


def quizOf(*rows, language="pl"):
    quiz = Quiz(title="Quiz", id=uuid.uuid4(), language=language)
    quiz.questions = [
        Question(id=uuid.uuid4(), position=i, type="open", text=f"P{i}", category=c, difficulty=d, points=p)
        for i, (c, d, p) in enumerate(rows)
    ]
    return quiz


def test_board_from_categories_sorted_by_difficulty():
    quiz = quizOf(("Historia", 3, None), ("historia ", 1, None), ("Chemia", 1, 1000), ("Chemia", 2, 500))
    hist, chem = propose(quiz)
    q = [str(x.id) for x in quiz.questions]
    assert hist.name == "Historia" and [(t.questionId, t.value) for t in hist.tiles] == [
        (q[1], 100),
        (q[0], 200),
    ]
    # wlasne, rozne punkty zostaja
    assert [(t.questionId, t.value) for t in chem.tiles] == [(q[3], 500), (q[2], 1000)]


def test_board_without_categories_and_limits():
    cats = propose(quizOf(*[(None, 1 + i % 3, None) for i in range(12)]))
    assert [c.name for c in cats] == ["Kategoria 1", "Kategoria 2"]
    assert [len(c.tiles) for c in cats] == [10, 2]
    assert [len(c.tiles) for c in propose(quizOf(*[(None, 1, None)] * 25))] == [10, 10, 5]
    big = propose(quizOf(*[(f"K{i % 8}", 1, None) for i in range(96)]))
    assert len(big) == 6 and all([t.value for t in c.tiles] == list(range(100, 1001, 100)) for c in big)
    # jedna kategoria: reszta pytan tworzy kolejna
    assert [c.name for c in propose(quizOf(("A", 1, None), (None, 1, None), language="en"))] == [
        "A",
        "Category 2",
    ]


# 21 pytan: 10, 10, 1; kazde pytanie raz, kategorie mieszaja trudnosc
def test_full_categories_first():
    quiz = quizOf(*[(None, 1 + i // 7, None) for i in range(21)])
    cats = propose(quiz)
    assert [len(c.tiles) for c in cats] == [10, 10, 1]
    assert len({t.questionId for c in cats for t in c.tiles}) == 21
    level = {str(q.id): q.difficulty for q in quiz.questions}
    assert {level[t.questionId] for t in cats[0].tiles} == {1, 2, 3}
    topic = topics(quiz)[0]
    assert [(c.name, len(c.tiles)) for c in topic.categories] == [
        ("Quiz 1", 10),
        ("Quiz 2", 10),
        ("Quiz 3", 1),
    ]
    # do 10 pytan: jedna kategoria, bez dzielenia na pol
    assert [len(c.tiles) for c in propose(quizOf(*[(None, 1, None)] * 10))] == [10]
    assert [len(c.tiles) for c in propose(quizOf(*[(None, 1, None)] * 11))] == [10, 1]
    # nazwane kategorie tez sie dziela, ale nie wypychaja innych z planszy
    many = propose(quizOf(*[("A", 1, None)] * 60, *[("B", 1, None)] * 3))
    assert [len(c.tiles) for c in many] == [10] * 5 + [3] and many[-1].name == "B"


def test_untouched_board_is_not_saved():
    quiz = quizOf(*[(None, 1, None)] * 12)
    board = Board(categories=[c.model_dump() for c in propose(quiz)])
    assert toSave(quiz, board) is None
    board.categories[0].name = "Moja"
    assert toSave(quiz, board)["categories"][0]["name"] == "Moja"


def test_saved_board_drops_deleted_questions():
    quiz = quizOf((None, 1, None), (None, 1, None))
    q = [str(x.id) for x in quiz.questions]
    tiles = [{"questionId": q[1], "value": 700}, {"questionId": str(uuid.uuid4()), "value": 800}]
    quiz.jeopardyBoard = {"categories": [{"name": "Moja", "tiles": tiles}]}
    d = draft(quiz, True)
    assert d.saved and [(c.name, [t.value for t in c.tiles]) for c in d.categories] == [("Moja", [700])]


def test_board_validation():
    tile = {"questionId": "x", "value": 100}
    assert Board(categories=[{"name": "A", "tiles": [tile]}])  # jedna kategoria wystarczy
    with pytest.raises(ValidationError):
        Board(categories=[])
    with pytest.raises(ValidationError):
        Board(categories=[{"name": "A", "tiles": [tile]}, {"name": "B", "tiles": [tile]}])  # powtorka
