from httpx import ASGITransport, AsyncClient

from app.main import app
from tests.helpers import registerAndLogin
from tests.test_quizzes import MULTI, OPEN, SINGLE, addQ, newQuiz

# pola, ktorych gracz nie moze zobaczyc przed odpowiedzia
SECRET = (
    "isCorrect",
    "accepted",
    "fuzzyThreshold",
    "caseSensitive",
    "ignoreAccents",
    "explanation",
    "sourceQuote",
)


def leaked(quiz: dict) -> list[str]:
    found = set()
    for q in quiz["questions"]:
        found |= {k for k in SECRET if k in q}
        for o in q["options"]:
            found |= {k for k in SECRET if k in o}
    return sorted(found)


async def setupQuizzes(client, outbox):
    await registerAndLogin(client, outbox)
    public = await newQuiz(client, "Publiczny", visibility="public")
    link = await newQuiz(client, "Z linku", visibility="unlisted")
    for quiz in (public, link):
        for body in ({**SINGLE, "explanation": "Fe od ferrum."}, MULTI, OPEN):
            assert (await addQ(client, quiz["id"], body)).status_code == 201
    return public, link


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@ Dostep @@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


async def test_owner_sees_everything_others_see_nothing(client, other, outbox):
    public, link = await setupQuizzes(client, outbox)
    mine = (await client.get(f"/api/quizzes/{public['id']}")).json()
    assert set(SECRET) - {"isCorrect"} <= set(mine["questions"][0])
    assert "isCorrect" in mine["questions"][0]["options"][0]
    assert mine["questions"][0]["explanation"] == "Fe od ferrum."

    # obcy zalogowany: quiz publiczny i z linku
    await registerAndLogin(other, outbox, email="bartek@example.com", username="bartek")
    assert leaked((await other.get(f"/api/quizzes/{public['id']}")).json()) == []
    assert leaked((await other.get(f"/api/shared/{link['shareToken']}")).json()) == []

    # gosc bez konta
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as guest:
        assert leaked((await guest.get(f"/api/quizzes/{public['id']}")).json()) == []
        shared = (await guest.get(f"/api/shared/{link['shareToken']}")).json()
        assert leaked(shared) == [] and len(shared["questions"]) == 3


async def test_guest_preview_checks_answers_on_server(client, outbox):
    _, link = await setupQuizzes(client, outbox)
    full = {q["type"]: q for q in (await client.get(f"/api/quizzes/{link['id']}")).json()["questions"]}
    token = link["shareToken"]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as guest:
        await guest.get("/api/health")
        csrf = {"X-CSRF-Token": guest.cookies.get("qf_csrf", "")}
        quiz = (await guest.get(f"/api/shared/{token}")).json()
        byType = {q["type"]: q for q in quiz["questions"]}

        async def check(qtype, body):
            url = f"/api/questions/{byType[qtype]['id']}/check"
            res = await guest.post(url, params={"token": token}, json=body, headers=csrf)
            assert res.status_code == 200, res.text
            return res.json()

        good = [o["id"] for o in full["single"]["options"] if o["isCorrect"]]
        bad = [o["id"] for o in full["single"]["options"] if not o["isCorrect"]][:1]
        out = await check("single", {"optionIds": good})
        assert out["correct"] and out["correctOptionIds"] == good and out["explanation"] == "Fe od ferrum."
        assert not (await check("single", {"optionIds": bad}))["correct"]

        allGood = [o["id"] for o in full["multi"]["options"] if o["isCorrect"]]
        assert (await check("multi", {"optionIds": allGood}))["correct"]
        assert not (await check("multi", {"optionIds": allGood[:1]}))["correct"]

        out = await check("open", {"odp": "warszawa"})
        assert out["correct"] and out["accepted"] == ["Warszawa"]
        assert not (await check("open", {"odp": "Kraków"}))["correct"]
