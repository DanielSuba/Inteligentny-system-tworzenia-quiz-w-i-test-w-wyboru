from collections import Counter

from app.modes import jeopardy, kahoot, learn
from app.modes.base import QuizFacts
from tests.helpers import registerAndLogin
from tests.test_quizzes import OPEN, SINGLE, addQ, newQuiz


def modeOf(quiz: dict, modeId: str) -> dict:
    return next(m for m in quiz["modes"] if m["id"] == modeId)


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@ Reguly @@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


def test_rules_of_each_mode():
    empty = QuizFacts()
    one = QuizFacts(count=1, types=Counter(single=1))
    assert learn.check(empty)[0].code == "min_questions" and not learn.check(one)
    assert kahoot.check(empty) and not kahoot.check(one)

    board = QuizFacts(count=4, categories=Counter(historia=2, chemia=2))
    assert not jeopardy.check(board)
    small = QuizFacts(count=4, categories=Counter(historia=3, chemia=1))
    issue = jeopardy.check(small)[0]
    assert issue.code == "jeopardy_categories" and issue.need == 2 and issue.have == 1


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@ API @@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


async def test_quiz_shows_modes_in_detail_and_list(client, outbox):
    await registerAndLogin(client, outbox)
    quiz = await newQuiz(client)
    assert modeOf(quiz, "learn")["available"] is False
    for cat in ("Historia", "historia ", "Chemia", "Chemia"):
        await addQ(client, quiz["id"], {**SINGLE, "category": cat})
    detail = (await client.get(f"/api/quizzes/{quiz['id']}")).json()
    assert modeOf(detail, "learn")["available"] and modeOf(detail, "jeopardy")["possible"]
    assert modeOf(detail, "kahoot")["ready"] and modeOf(detail, "jeopardy")["ready"] is False
    listed = (await client.get("/api/quizzes")).json()[0]
    assert listed["modes"] == detail["modes"]


async def test_author_can_only_narrow_modes(client, outbox):
    await registerAndLogin(client, outbox)
    quiz = await newQuiz(client)
    await addQ(client, quiz["id"], OPEN)
    res = await client.patch(f"/api/quizzes/{quiz['id']}", json={"disabledModes": ["learn", "learn"]})
    learnMode = modeOf(res.json(), "learn")
    assert learnMode["possible"] and learnMode["disabled"] and not learnMode["available"]
    # nieznany tryb odrzucony
    bad = await client.patch(f"/api/quizzes/{quiz['id']}", json={"disabledModes": ["poker"]})
    assert bad.status_code == 422
    # wylaczona nauka: sesja sie nie zacznie
    start = await client.post("/api/learn/sessions", json={"quizId": quiz["id"]})
    assert start.status_code == 409 and start.json()["detail"] == "mode_unavailable"
    # niespelnionego trybu nie da sie "wlaczyc": pusta lista wylaczen nie robi z Jeopardy trybu dostepnego
    res = await client.patch(f"/api/quizzes/{quiz['id']}", json={"disabledModes": []})
    assert modeOf(res.json(), "learn")["available"] and not modeOf(res.json(), "jeopardy")["available"]


async def test_play_list_shows_only_available_quizzes(client, other, outbox):
    await registerAndLogin(client, outbox)
    good = await newQuiz(client, "Dobry")
    await addQ(client, good["id"], SINGLE)
    await newQuiz(client, "Pusty")
    off = await newQuiz(client, "Wylaczony")
    await addQ(client, off["id"], SINGLE)
    await client.patch(f"/api/quizzes/{off['id']}", json={"disabledModes": ["learn"]})
    pub = await newQuiz(client, "Publiczny", visibility="public")
    await addQ(client, pub["id"], SINGLE)
    hidden = await newQuiz(client, "Prywatny cudzy")
    await addQ(client, hidden["id"], SINGLE)

    res = (await client.get("/api/play/learn/quizzes")).json()
    assert {q["title"] for q in res["quizzes"]} == {"Dobry", "Publiczny", "Prywatny cudzy"}
    assert res["hidden"] == 2

    await registerAndLogin(other, outbox, email="bartek@example.com", username="bartek")
    res = (await other.get("/api/play/learn/quizzes", params={"q": "pub"})).json()
    assert [q["title"] for q in res["quizzes"]] == ["Publiczny"]
    assert (await other.get("/api/play/poker/quizzes")).status_code == 404
    modes = (await other.get("/api/modes")).json()
    assert [m["id"] for m in modes] == ["learn", "test", "kahoot", "jeopardy"]
