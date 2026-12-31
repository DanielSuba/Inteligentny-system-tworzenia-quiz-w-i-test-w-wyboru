import asyncio
import json

from sqlalchemy import select

from app.db.session import makeSession
from app.game.manager import manager
from app.game.models import PlayerAnswer
from tests.helpers import registerAndLogin
from tests.test_game_live import Peer, http, live  # noqa: F401
from tests.test_quizzes import OPEN, SINGLE, TF, addQ, newQuiz


async def jeopardyQuiz(client, outbox, **extra):
    await registerAndLogin(client, outbox)
    quiz = await newQuiz(client, **extra)
    for body, cat in ((SINGLE, "Chemia"), (TF, "Chemia"), (OPEN, "Geografia")):
        assert (await addQ(client, quiz["id"], {**body, "category": cat})).status_code == 201
    return quiz


async def test_board_draft_saved_with_game(client, other, outbox):
    quiz = await jeopardyQuiz(client, outbox, visibility="public")
    draft = (await client.get(f"/api/jeopardy/{quiz['id']}/board")).json()
    assert [(c["name"], [t["value"] for t in c["tiles"]]) for c in draft["categories"]] == [
        ("Chemia", [100, 200]),
        ("Geografia", [100]),
    ]
    assert draft["canSave"] and not draft["saved"] and len(draft["questions"]) == 3
    assert "isCorrect" not in json.dumps(draft) and "Warszawa" not in json.dumps(draft)

    board = {"categories": draft["categories"]}
    board["categories"][0].update(name="Pierwiastki")
    board["categories"][0]["tiles"][0]["value"] = 500
    res = await client.post("/api/jeopardy/games", json={"quizId": quiz["id"], "board": board})
    assert res.status_code == 201, res.text
    again = (await client.get(f"/api/jeopardy/{quiz['id']}/board")).json()
    assert again["saved"] and again["categories"] == board["categories"]
    # punkty i kategorie pytan (Kahoot) zostaja bez zmian
    q = (await client.get(f"/api/quizzes/{quiz['id']}")).json()["questions"][0]
    assert q["points"] is None and q["category"] == "Chemia"

    # cudzy publiczny quiz: mozna zagrac, ale uklad autora zostaje
    await registerAndLogin(other, outbox, email="bartek@example.com", username="bartek")
    foreign = (await other.get(f"/api/jeopardy/{quiz['id']}/board")).json()
    assert not foreign["canSave"]
    board["categories"][0]["name"] = "Zmiana"
    assert (
        await other.post("/api/jeopardy/games", json={"quizId": quiz["id"], "board": board})
    ).status_code == 201
    kept = (await client.get(f"/api/jeopardy/{quiz['id']}/board")).json()
    assert kept["categories"][0]["name"] == "Pierwiastki"

    board["categories"][0]["tiles"][0]["questionId"] = "x"
    bad = await client.post("/api/jeopardy/games", json={"quizId": quiz["id"], "board": board})
    assert bad.status_code == 409 and bad.json()["detail"] == "board_outdated"


# kategorie z kilku quizow: wlasnych i publicznych, bez dostepu do cudzych prywatnych
async def test_board_from_many_quizzes(client, other, outbox):
    quiz = await jeopardyQuiz(client, outbox)
    second = await newQuiz(client, title="Historia")
    for body in (SINGLE, OPEN):
        await addQ(client, second["id"], body)
    draft = (await client.get(f"/api/jeopardy/{quiz['id']}/board")).json()
    assert [t["name"] for t in draft["topics"]] == ["Chemia", "Geografia"]
    more = (await client.get(f"/api/jeopardy/{second['id']}/board?fresh=true")).json()
    assert [(t["name"], len(t["questionIds"])) for t in more["topics"]] == [("Historia", 2)]

    topic = more["topics"][0]
    mixed = [draft["categories"][0], topic["categories"][0]]
    body = {"quizId": quiz["id"], "board": {"categories": mixed}}
    res = await client.post("/api/jeopardy/games", json=body)
    assert res.status_code == 201, res.text
    questions = manager.get(res.json()["code"]).state.questions
    assert [q["category"] for q in questions] == ["Chemia", "Chemia", "Historia", "Historia"]
    # uklad wraca razem z tematami drugiego quizu
    again = (await client.get(f"/api/jeopardy/{quiz['id']}/board")).json()
    assert again["saved"] and again["categories"] == mixed
    assert [t["name"] for t in again["topics"]] == ["Chemia", "Geografia", "Historia"]

    # cudzy prywatny quiz: pytan nie da sie wziac, publiczny mozna
    await registerAndLogin(other, outbox, email="bartek@example.com", username="bartek")
    mine = await newQuiz(other, title="Moj")
    for b in (SINGLE, TF):
        await addQ(other, mine["id"], b)
    own = (await other.get(f"/api/jeopardy/{mine['id']}/board")).json()["topics"][0]
    body = {
        "quizId": mine["id"],
        "board": {"categories": [own["categories"][0], mixed[1]]},
    }
    bad = await other.post("/api/jeopardy/games", json=body)
    assert bad.status_code == 409 and bad.json()["detail"] == "board_outdated"
    await client.patch(f"/api/quizzes/{second['id']}", json={"visibility": "public"})
    assert (await other.post("/api/jeopardy/games", json=body)).status_code == 201
    # quiz znow prywatny: jego pytania znikaja z zapisanego ukladu
    await client.patch(f"/api/quizzes/{second['id']}", json={"visibility": "private"})
    left = (await other.get(f"/api/jeopardy/{mine['id']}/board")).json()
    assert [c["name"] for c in left["categories"]] == ["Moj"] and len(left["questions"]) == 2


async def test_live_game_with_screen_and_late_player(live, outbox):  # noqa: F811
    host = await http(live)
    quiz = await jeopardyQuiz(host, outbox)
    board = {"categories": (await host.get(f"/api/jeopardy/{quiz['id']}/board")).json()["categories"]}
    code = (await host.post("/api/jeopardy/games", json={"quizId": quiz["id"], "board": board})).json()[
        "code"
    ]
    guest = await http(live)
    ola = (await guest.post(f"/api/games/{code}/join", json={"nickname": "Ola"})).json()
    hostPeer, player, screen, late = Peer(), Peer(), Peer(), Peer()
    cookie = "; ".join(f"{k}={v}" for k, v in host.cookies.items())
    await hostPeer.connect(live, {"code": code, "host": True}, cookie)
    await player.connect(live, {"code": code, "token": ola["playerToken"]})
    await screen.connect(live, {"code": code, "screen": True})
    assert (await screen.waitFor("lobby"))["host"] is None
    # ekran nie steruje gra
    assert (await screen.sio.call("host", {"action": "start"}))["error"] == "not_host"
    assert (await hostPeer.sio.call("host", {"action": "start"}))["ok"]

    info = (await guest.get(f"/api/games/{code}")).json()
    assert info["mode"] == "jeopardy" and info["joinable"]
    jan = (await guest.post(f"/api/games/{code}/join", json={"nickname": "Jan"})).json()
    await late.connect(live, {"code": code, "token": jan["playerToken"]})
    assert [p["nickname"] for p in (await late.waitFor("board"))["players"]] == ["Ola", "Jan"]

    key = player.states[-1]["categories"][1]["tiles"][0]["key"]
    assert (await player.sio.call("answer", {"action": "pick", "questionKey": key}))["ok"]
    await player.waitFor("question")
    say = {"action": "answer", "questionKey": key}
    await player.sio.call("answer", {**say, "odp": "Lublin"})
    # restart serwera w trakcie pytania: gra wraca z odpowiedzia
    await asyncio.sleep(0.1)
    manager.games.clear()
    assert await manager.restore() == 1
    engine = manager.get(code)
    assert len(engine.state.current()) == 1 and engine.state.phase == "question"
    for p in (hostPeer, player, screen, late):
        assert "Warszawa" not in json.dumps(p.states)
        await p.sio.disconnect()
    hostPeer, late = Peer(), Peer()
    await hostPeer.connect(live, {"code": code, "host": True}, cookie)
    await late.connect(live, {"code": code, "token": jan["playerToken"]})
    await late.sio.call("answer", {**say, "odp": "Warszawa"})
    rows = (await hostPeer.waitFor("judging"))["host"]["rows"]
    assert [(r["nickname"], r["points"]) for r in rows] == [("Ola", -100), ("Jan", 100)]
    await hostPeer.sio.call("host", {"action": "confirm"})
    assert (await late.waitFor("reveal"))["results"][0]["odp"] == "Lublin"
    await hostPeer.sio.call("host", {"action": "end"})
    await late.waitFor("finished")
    async with makeSession() as db:
        saved = (await db.scalars(select(PlayerAnswer))).all()
    assert sorted((a.points, a.isCorrect) for a in saved) == [(-100, False), (100, True)]
    for c in (host, guest):
        await c.aclose()
    for p in (hostPeer, late):
        await p.sio.disconnect()
