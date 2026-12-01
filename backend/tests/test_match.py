import json
import uuid

import pytest
from sqlalchemy import select

from app.db.session import makeSession
from app.game.modes.kahoot import KahootMode
from app.game.schemas import AnswerEvent
from app.game.views import gameView
from app.linktest.models import TestAnswer
from app.quizzes.matching import gradeMatch
from tests.helpers import registerAndLogin
from tests.test_game_engine import makeGame
from tests.test_learn import nextQ, start
from tests.test_linktest import guestClient
from tests.test_quizzes import SINGLE, addQ, newQuiz

# kwiaty do kolorow: 3 wiadra, roza i tulipan do czerwonego, chaber do niebieskiego,
# slonecznik do zoltego, "kamien" to pulapka (nie pasuje nigdzie)
MATCH = {
    "type": "match",
    "text": "Dopasuj kwiaty do kolorow",
    "buckets": ["Czerwony", "Niebieski", "Zolty"],
    "options": [
        {"text": "Roza", "bucket": 0},
        {"text": "Tulipan", "bucket": 0},
        {"text": "Chaber", "bucket": 1},
        {"text": "Slonecznik", "bucket": 2},
        {"text": "Kamien", "bucket": None},
    ],
}


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@ Ocena @@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@

ITEMS = [("r", 0), ("t", 0), ("c", 1), ("s", 2), ("k", None)]
ALL_GOOD = {"r": 0, "t": 0, "c": 1, "s": 2}


def test_grade_all_or_nothing_with_allowed_errors():
    assert gradeMatch(ITEMS, ALL_GOOD).fraction == 1.0
    oneWrong = {**ALL_GOOD, "c": 2}
    r = gradeMatch(ITEMS, oneWrong)
    assert (r.correct, r.fraction, r.errors, r.wrong) == (False, 0.0, 1, ["c"])
    assert gradeMatch(ITEMS, oneWrong, maxErrors=1).correct
    # pulapka w wiadrze i pominiety element to tez bledy
    assert gradeMatch(ITEMS, {**ALL_GOOD, "k": 1}).errors == 1
    assert gradeMatch(ITEMS, {"r": 0, "t": 0, "c": 1}).errors == 1
    assert gradeMatch(ITEMS, {}).errors == 4


def test_grade_penalty_and_per_item():
    twoWrong = {**ALL_GOOD, "c": 0, "s": 1}
    assert gradeMatch(ITEMS, twoWrong, "penalty", penalty=25).fraction == 0.5
    assert gradeMatch(ITEMS, twoWrong, "penalty", penalty=60).fraction == 0.0  # nie ponizej zera
    assert gradeMatch(ITEMS, twoWrong, "perItem").fraction == 0.6  # 3 z 5 dobrze (pulapka tez sie liczy)
    assert not gradeMatch(ITEMS, twoWrong, "perItem", maxErrors=1).correct
    assert gradeMatch(ITEMS, twoWrong, "perItem", maxErrors=2).correct


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@ API @@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


@pytest.mark.parametrize(
    "change",
    [
        {"buckets": ["Jeden"]},
        {"buckets": ["A", "a", "B"]},
        {"options": [{"text": "Roza", "bucket": 0}]},
        {"options": [{"text": "Roza", "bucket": 5}, {"text": "Tulipan", "bucket": 0}]},
        {"options": [{"text": "Roza"}, {"text": "Tulipan"}]},  # wszystko pulapki
        {"maxErrors": 5},
    ],
)
async def test_match_validation(client, outbox, change):
    await registerAndLogin(client, outbox)
    quiz = await newQuiz(client)
    assert (await addQ(client, quiz["id"], {**MATCH, **change})).status_code == 422


async def test_buckets_only_for_match(client, outbox):
    await registerAndLogin(client, outbox)
    quiz = await newQuiz(client)
    assert (await addQ(client, quiz["id"], {**SINGLE, "buckets": ["A", "B"]})).status_code == 422


async def test_match_saved_hidden_and_checked_on_server(client, other, outbox):
    await registerAndLogin(client, outbox)
    quiz = await newQuiz(client, visibility="public")
    res = await addQ(client, quiz["id"], {**MATCH, "matchScoring": "perItem", "maxErrors": 1})
    assert res.status_code == 201, res.text
    q = res.json()
    assert q["buckets"] == MATCH["buckets"] and q["matchScoring"] == "perItem" and q["maxErrors"] == 1
    assert [o["bucket"] for o in q["options"]] == [0, 0, 1, 2, None]
    ids = {o["text"]: o["id"] for o in q["options"]}

    # cudzy gracz: wiadra tak, przypisania nie
    await registerAndLogin(other, outbox, email="b@example.com", username="bartek")
    player = (await other.get(f"/api/quizzes/{quiz['id']}")).json()["questions"][0]
    assert player["buckets"] == MATCH["buckets"] and "bucket" not in json.dumps(player["options"])

    body = {"matches": {ids["Roza"]: 0, ids["Tulipan"]: 0, ids["Chaber"]: 2, ids["Slonecznik"]: 2}}
    out = (await other.post(f"/api/questions/{q['id']}/check", json=body)).json()
    assert out["correct"] and out["fraction"] == 0.8  # 1 blad dopuszczony, 4 z 5 dobrze
    assert out["correctMatches"] == {
        ids["Roza"]: 0,
        ids["Tulipan"]: 0,
        ids["Chaber"]: 1,
        ids["Slonecznik"]: 2,
    }

    dup = await client.post(f"/api/questions/{q['id']}/duplicate")
    assert dup.json()["buckets"] == MATCH["buckets"] and dup.json()["options"][4]["bucket"] is None


async def test_match_in_learning(client, outbox):
    await registerAndLogin(client, outbox)
    quiz = await newQuiz(client)
    full = (await addQ(client, quiz["id"], MATCH)).json()
    s = await start(client, quiz["id"])
    q = (await nextQ(client, s["id"]))["question"]
    assert q["buckets"] == MATCH["buckets"] and sorted(o["text"] for o in q["options"]) == sorted(
        o["text"] for o in MATCH["options"]
    )
    good = {o["id"]: o["bucket"] for o in full["options"] if o["bucket"] is not None}
    out = (
        await client.post(
            f"/api/learn/sessions/{s['id']}/answer", json={"questionId": q["id"], "matches": good}
        )
    ).json()
    assert out["correct"] and out["box"] == 1 and out["correctMatches"] == good


async def test_match_in_link_test(client, outbox):
    await registerAndLogin(client, outbox)
    quiz = await newQuiz(client)
    for i in range(5):
        body = {**MATCH, "text": f"Dopasuj {i}", "matchScoring": "penalty", "penalty": 50}
        assert (await addQ(client, quiz["id"], body)).status_code == 201
    full = {q["id"]: q for q in (await client.get(f"/api/quizzes/{quiz['id']}")).json()["questions"]}
    test = (await client.post(f"/api/quizzes/{quiz['id']}/tests", json={"showAnswers": True})).json()

    guest = await guestClient()
    state = (
        await guest.post(f"/api/test/{test['token']}/attempts", json={"nickname": "Ola", "consent": True})
    ).json()
    guest.headers["X-Attempt-Token"] = state.pop("attemptToken")
    while state["question"]:
        q = state["question"]
        assert q["buckets"] == MATCH["buckets"] and "bucket" not in json.dumps(q["options"])
        placed = {o["id"]: o["bucket"] for o in full[q["id"]]["options"] if o["bucket"] is not None}
        placed[next(iter(placed))] = 2  # jeden blad -> niezaliczone, polowa punktow
        res = await guest.post(
            f"/api/test/{test['token']}/attempt/answer", json={"questionId": q["id"], "matches": placed}
        )
        state = res.json()
    assert state["result"]["score"] == 0
    assert "Roza → Czerwony" in state["result"]["review"][0]["correctAnswers"]
    async with makeSession() as db:
        rows = (await db.scalars(select(TestAnswer))).all()
    assert all(r.answer["fraction"] == 0.5 and not r.isCorrect for r in rows)
    await guest.aclose()


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@ Gra @@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


def gameMatch(scoring="perItem"):
    opts = []
    for j, (text, bucket) in enumerate([("Roza", 0), ("Chaber", 1), ("Kamien", None)]):
        i = str(uuid.uuid4())
        opts.append(
            {"id": i, "sourceId": i, "key": f"o{j}", "text": text, "isCorrect": False, "bucket": bucket}
        )
    i = str(uuid.uuid4())
    return {
        "id": i,
        "sourceId": i,
        "key": "q0",
        "type": "match",
        "text": "Dopasuj",
        "explanation": "",
        "media": None,
        "accepted": [],
        "fuzzyThreshold": 85,
        "caseSensitive": False,
        "ignoreAccents": True,
        "buckets": ["Czerwony", "Niebieski"],
        "matchScoring": scoring,
        "maxErrors": 0,
        "penalty": 25,
        "options": opts,
        "timeLimitS": 10,
        "points": 900,
    }


async def test_match_in_game_partial_points_and_secrecy():
    e, _ = makeGame([gameMatch()], display="shared_screen", speedBonus=False)
    assert isinstance(e.mode, KahootMode)
    await e.start()
    g = e.state
    # pilot na wspolnym ekranie: elementy i wiadra z tekstem, bez przypisan
    v = gameView(g, "Ola")
    assert v.question.buckets == ["Czerwony", "Niebieski"] and v.question.options[0].text == "Roza"
    assert v.reveal is None and '"bucket"' not in v.question.model_dump_json()
    await e.answer("Ola", AnswerEvent(questionKey="q0", matches={"o0": 0, "o1": 1}))
    await e.answer("Ala", AnswerEvent(questionKey="q0", matches={"o0": 1, "o1": 1}))  # 1 blad z 3
    assert g.phase == "reveal"
    assert g.players["Ola"].score == 900 and g.players["Ola"].streak == 1
    assert g.players["Ala"].score == 600 and g.players["Ala"].streak == 0  # 2/3 punktow, bez serii
    assert gameView(g, "Ola").reveal.correctMatches == {"o0": 0, "o1": 1}
    await e.close()
