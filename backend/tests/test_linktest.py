import json

from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.db.session import makeSession
from app.linktest.models import TestAnswer, TestAttempt
from app.main import app
from tests.helpers import registerAndLogin
from tests.test_quizzes import MULTI, OPEN, SINGLE, TF, addQ, newQuiz

SECRET = ("isCorrect", "accepted", "explanation", "sourceQuote", "fuzzyThreshold", "correctAnswers")


async def quizFive(client, outbox, **extra):
    await registerAndLogin(client, outbox)
    quiz = await newQuiz(client, "Chemia", **extra)
    for body in (
        SINGLE,
        MULTI,
        TF,
        OPEN,
        {**SINGLE, "text": "Symbol tlenu?", "options": [{"text": "O", "isCorrect": True}, {"text": "Ox"}]},
    ):
        assert (await addQ(client, quiz["id"], body)).status_code == 201
    return quiz


async def guestClient():
    c = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
    await c.get("/api/health")
    c.headers["X-CSRF-Token"] = c.cookies.get("qf_csrf", "")
    return c


# poprawna odpowiedz na pytanie z kopii wlasciciela (pelne pytania z edytora)
def goodAnswer(full: dict, q: dict) -> dict:
    src = full[q["id"]]
    if src["type"] == "open":
        return {"odp": src["accepted"][0]}
    return {"optionIds": [o["id"] for o in src["options"] if o["isCorrect"]]}


def badAnswer(full: dict, q: dict) -> dict:
    src = full[q["id"]]
    if src["type"] == "open":
        return {"odp": "zupelnie zle"}
    return {"optionIds": [o["id"] for o in src["options"] if not o["isCorrect"]][:1]}


async def fullQuestions(client, quizId):
    return {q["id"]: q for q in (await client.get(f"/api/quizzes/{quizId}")).json()["questions"]}


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@ Przebieg testu @@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


async def test_guest_completes_test_and_score_matches_db(client, outbox):
    quiz = await quizFive(client, outbox)
    test = (await client.post(f"/api/quizzes/{quiz['id']}/tests", json={})).json()
    assert test["questionCount"] == 5 and test["status"] == "open" and test["title"] == "Chemia"
    full = await fullQuestions(client, quiz["id"])

    guest = await guestClient()
    info = (await guest.get(f"/api/test/{test['token']}")).json()
    assert info == {"title": "Chemia", "questionCount": 5, "open": True}
    bad = await guest.post(f"/api/test/{test['token']}/attempts", json={"nickname": "Ola", "consent": False})
    assert bad.status_code == 422  # bez zgody nie ma podejscia

    res = await guest.post(f"/api/test/{test['token']}/attempts", json={"nickname": "Ola", "consent": True})
    assert res.status_code == 201
    state = res.json()
    guest.headers["X-Attempt-Token"] = state.pop("attemptToken")
    seen = []
    while state["question"]:
        q = state["question"]
        # w trakcie: zadnych poprawnych odpowiedzi ani informacji, czy odpowiedz byla dobra
        assert not any(k in json.dumps(state) for k in SECRET)
        body = goodAnswer(full, q) if len(seen) % 2 == 0 else badAnswer(full, q)
        seen.append(q["id"])
        res = await guest.post(
            f"/api/test/{test['token']}/attempt/answer", json={"questionId": q["id"], **body}
        )
        assert res.status_code == 200, res.text
        state = res.json()
    assert len(set(seen)) == 5
    result = state["result"]
    assert result["score"] == 3 and result["maxScore"] == 5 and result["pct"] == 60
    assert result["review"] is None  # pokazywanie odpowiedzi domyslnie wylaczone

    async with makeSession() as db:
        rows = (await db.scalars(select(TestAnswer))).all()
        attempt = (await db.scalars(select(TestAttempt))).one()
    assert sum(r.isCorrect for r in rows) == 3 and attempt.score == 3 and attempt.finishedAt
    assert all(r.responseMs >= 0 for r in rows) and attempt.userId is None
    await guest.aclose()


async def test_answers_shown_only_when_enabled(client, outbox):
    quiz = await quizFive(client, outbox)
    test = (await client.post(f"/api/quizzes/{quiz['id']}/tests", json={"showAnswers": True})).json()
    full = await fullQuestions(client, quiz["id"])
    guest = await guestClient()
    state = (
        await guest.post(f"/api/test/{test['token']}/attempts", json={"nickname": "Ola", "consent": True})
    ).json()
    guest.headers["X-Attempt-Token"] = state.pop("attemptToken")
    while state["question"]:
        q = state["question"]
        state = (
            await guest.post(
                f"/api/test/{test['token']}/attempt/answer",
                json={"questionId": q["id"], **goodAnswer(full, q)},
            )
        ).json()
    review = state["result"]["review"]
    assert len(review) == 5 and all(r["correct"] for r in review) and review[0]["correctAnswers"]
    await guest.aclose()


async def test_editing_quiz_does_not_change_test(client, outbox):
    quiz = await quizFive(client, outbox)
    test = (await client.post(f"/api/quizzes/{quiz['id']}/tests", json={})).json()
    qid = next(iter(await fullQuestions(client, quiz["id"])))
    await client.put(f"/api/questions/{qid}", json={**SINGLE, "text": "Zmieniona tresc?"})
    guest = await guestClient()
    state = (
        await guest.post(f"/api/test/{test['token']}/attempts", json={"nickname": "Ola", "consent": True})
    ).json()
    guest.headers["X-Attempt-Token"] = state.pop("attemptToken")
    texts = []
    while state["question"]:
        q = state["question"]
        texts.append(q["text"])
        state = (
            await guest.post(
                f"/api/test/{test['token']}/attempt/answer", json={"questionId": q["id"], "odp": "x"}
            )
        ).json()
    assert "Zmieniona tresc?" not in texts and SINGLE["text"] in texts
    await guest.aclose()


async def test_resume_same_browser_and_closed_test(client, outbox):
    quiz = await quizFive(client, outbox)
    test = (await client.post(f"/api/quizzes/{quiz['id']}/tests", json={})).json()
    guest = await guestClient()
    state = (
        await guest.post(f"/api/test/{test['token']}/attempts", json={"nickname": "Ola", "consent": True})
    ).json()
    token = state.pop("attemptToken")
    first = state["question"]["id"]
    # powrot z tej samej przegladarki: to samo podejscie i to samo pytanie
    again = (await guest.get(f"/api/test/{test['token']}/attempt", headers={"X-Attempt-Token": token})).json()
    assert again["question"]["id"] == first and again["position"] == 0
    assert (
        await guest.get(f"/api/test/{test['token']}/attempt", headers={"X-Attempt-Token": "obcy"})
    ).status_code == 404
    # tylko biezace pytanie
    other = await guest.post(
        f"/api/test/{test['token']}/attempt/answer",
        json={"questionId": quiz["id"], "odp": "x"},
        headers={"X-Attempt-Token": token},
    )
    assert other.status_code == 409

    await client.patch(f"/api/tests/{test['id']}", json={"status": "closed"})
    closed = await guest.post(
        f"/api/test/{test['token']}/attempts", json={"nickname": "Ala", "consent": True}
    )
    assert closed.status_code == 409 and closed.json()["detail"] == "test_closed"
    ans = await guest.post(
        f"/api/test/{test['token']}/attempt/answer",
        json={"questionId": first, "odp": "x"},
        headers={"X-Attempt-Token": token},
    )
    assert ans.status_code == 409
    await guest.aclose()


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@ Autor @@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


async def test_rules_owner_only_and_min_questions(client, other, outbox):
    await registerAndLogin(client, outbox)
    small = await newQuiz(client, "Maly", visibility="public")
    await addQ(client, small["id"], SINGLE)
    res = await client.post(f"/api/quizzes/{small['id']}/tests", json={})
    assert res.status_code == 409 and res.json()["detail"] == "mode_unavailable"

    quiz = await newQuiz(client, "Duzy", visibility="public")
    for _ in range(5):
        await addQ(client, quiz["id"], SINGLE)
    test = (await client.post(f"/api/quizzes/{quiz['id']}/tests", json={})).json()
    await registerAndLogin(other, outbox, email="bartek@example.com", username="bartek")
    assert (await other.post(f"/api/quizzes/{quiz['id']}/tests", json={})).status_code == 403
    assert (await other.get(f"/api/tests/{test['id']}/analysis")).status_code == 404
    # w zakladce "Graj" test pokazuje tylko wlasne quizy
    assert (await other.get("/api/play/test/quizzes")).json()["quizzes"] == []


async def test_delete_attempts_keeps_test(client, outbox):
    quiz = await quizFive(client, outbox)
    test = (await client.post(f"/api/quizzes/{quiz['id']}/tests", json={})).json()
    guest = await guestClient()
    await guest.post(f"/api/test/{test['token']}/attempts", json={"nickname": "Ola", "consent": True})
    await guest.post(f"/api/test/{test['token']}/attempts", json={"nickname": "Ala", "consent": True})
    listed = (await client.get(f"/api/quizzes/{quiz['id']}/tests")).json()
    assert listed[0]["started"] == 2 and listed[0]["finished"] == 0
    assert (await client.delete(f"/api/tests/{test['id']}/attempts")).status_code == 204
    listed = (await client.get(f"/api/quizzes/{quiz['id']}/tests")).json()
    assert listed[0]["started"] == 0
    assert (await client.delete(f"/api/tests/{test['id']}")).status_code == 204
    assert (await guest.get(f"/api/test/{test['token']}")).status_code == 404
    await guest.aclose()
