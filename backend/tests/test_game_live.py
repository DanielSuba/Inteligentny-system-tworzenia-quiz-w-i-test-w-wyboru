import asyncio
import json

import httpx
import pytest
import socketio
import uvicorn

from app.db.redis import redis
from app.game.manager import manager
from app.game.sockets import hostSids
from app.main import app
from tests.helpers import registerAndLogin
from tests.test_quizzes import OPEN, SINGLE, TF, addQ, newQuiz

SECRET = ("correctKeys", "isCorrect", "accepted", "answerKey", "explanation")


# prawdziwy serwer na losowym porcie (socket.io potrzebuje polaczenia sieciowego)
@pytest.fixture
async def live():
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning", lifespan="off")
    )
    task = asyncio.create_task(server.serve())
    while not server.started:
        await asyncio.sleep(0.02)
    manager.redis = redis
    port = server.servers[0].sockets[0].getsockname()[1]
    yield f"http://127.0.0.1:{port}"
    for e in list(manager.games.values()):
        await e.close()
    manager.games.clear()
    hostSids.clear()
    server.should_exit = True
    await task


async def http(base):
    c = httpx.AsyncClient(base_url=base)
    await c.get("/api/health")
    c.headers["X-CSRF-Token"] = c.cookies.get("qf_csrf", "")
    return c


class Peer:
    """klient socket.io z lista otrzymanych widokow"""

    def __init__(self):
        self.sio = socketio.AsyncClient(reconnection=False)
        self.states: list[dict] = []
        self.sio.on("state", lambda d: self.states.append(d))

    async def connect(self, base, auth, cookie=None):
        headers = {"Cookie": cookie} if cookie else {}
        await self.sio.connect(
            base, socketio_path="/ws/socket.io", auth=auth, headers=headers, transports=["websocket"]
        )

    async def waitFor(self, phase, timeout=5.0):
        for _ in range(int(timeout / 0.02)):
            if self.states and self.states[-1]["phase"] == phase:
                return self.states[-1]
            await asyncio.sleep(0.02)
        raise AssertionError(f"brak fazy {phase}: {[s['phase'] for s in self.states[-3:]]}")


async def hostGame(base, outbox, **settings):
    host = await http(base)
    await registerAndLogin(host, outbox)
    quiz = await newQuiz(host)
    for body in (SINGLE, TF, OPEN):
        await addQ(host, quiz["id"], body)
    res = await host.post("/api/games", json={"quizId": quiz["id"], "settings": settings})
    assert res.status_code == 201, res.text
    cookie = "; ".join(f"{k}={v}" for k, v in host.cookies.items())
    return host, quiz, res.json()["code"], cookie


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@ Przebieg gry @@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


async def test_guest_plays_and_answers_stay_secret_until_reveal(live, outbox):
    host, quiz, code, cookie = await hostGame(live, outbox, display="own_device")
    guest = await http(live)
    info = (await guest.get(f"/api/games/{code}")).json()
    assert info["phase"] == "lobby" and info["joinable"]
    joined = (await guest.post(f"/api/games/{code}/join", json={"nickname": "Ola"})).json()

    hostPeer, player = Peer(), Peer()
    await hostPeer.connect(live, {"code": code, "host": True}, cookie)
    await player.connect(live, {"code": code, "token": joined["playerToken"]})
    lobby = await player.waitFor("lobby")
    assert [p["nickname"] for p in lobby["players"]] == ["Ola"]

    assert (await hostPeer.sio.call("host", {"action": "start"}))["ok"]
    q = (await player.waitFor("question"))["question"]
    assert q["key"] == "q0" and q["text"]  # own_device: tresc na urzadzeniu gracza
    # w trakcie pytania host (ktory nie gra) widzi klucz, gracz nic
    assert hostPeer.states[-1]["host"]["answerKey"]
    before = json.dumps(player.states)
    assert not any(k in before for k in SECRET)

    ack = await player.sio.call("answer", {"questionKey": "q0", "optionKeys": [q["options"][1]["key"]]})
    assert ack == {"ok": True}
    # jedyny gracz odpowiedzial: pytanie konczy sie od razu, kolejna odpowiedz nie jest przyjmowana
    second = await player.sio.call("answer", {"questionKey": "q0", "optionKeys": ["o0"]})
    assert second["error"] == "not_accepting"
    reveal = await player.waitFor("reveal")
    assert reveal["reveal"]["correctKeys"] and reveal["me"]["lastCorrect"] is not None

    # prawdziwych id pytan gracz nie zna: klucz q0 nie dziala w POST /questions/{id}/check
    assert (await guest.post("/api/questions/q0/check", json={"odp": "x"})).status_code == 422
    for c in (host, guest):
        await c.aclose()
    await player.sio.disconnect()
    await hostPeer.sio.disconnect()


async def test_reconnect_keeps_player_and_score(live, outbox):
    host, _, code, cookie = await hostGame(live, outbox)
    guest = await http(live)
    joined = (await guest.post(f"/api/games/{code}/join", json={"nickname": "Ola"})).json()
    hostPeer, player = Peer(), Peer()
    await hostPeer.connect(live, {"code": code, "host": True}, cookie)
    await player.connect(live, {"code": code, "token": joined["playerToken"]})
    await hostPeer.sio.call("host", {"action": "start"})
    q = (await player.waitFor("question"))["question"]
    await player.sio.call("answer", {"questionKey": q["key"], "optionKeys": [q["options"][0]["key"]]})
    scored = (await player.waitFor("reveal"))["me"]["score"]

    # zamkniecie karty i powrot z tym samym tokenem: ten sam gracz, te same punkty, biezacy stan
    await player.sio.disconnect()
    await asyncio.sleep(0.2)
    assert any(not p["connected"] for p in hostPeer.states[-1]["players"])
    again = Peer()
    await again.connect(live, {"code": code, "token": joined["playerToken"]})
    state = await again.waitFor("reveal")
    assert state["me"]["id"] == joined["playerId"] and state["me"]["score"] == scored
    for c in (host, guest):
        await c.aclose()
    await again.sio.disconnect()
    await hostPeer.sio.disconnect()


async def test_wrong_host_and_bad_tokens_refused(live, outbox, other):
    host, _, code, _ = await hostGame(live, outbox)
    intruder = await http(live)
    await registerAndLogin(intruder, outbox, email="bartek@example.com", username="bartek")
    cookie = "; ".join(f"{k}={v}" for k, v in intruder.cookies.items())
    for auth, ck in (
        ({"code": code, "host": True}, cookie),
        ({"code": code, "token": "zly"}, None),
        ({"code": "000000"}, None),
    ):
        p = Peer()
        with pytest.raises(socketio.exceptions.ConnectionError):
            await p.connect(live, auth, ck)
    # nick zajety i za krotki
    guest = await http(live)
    assert (await guest.post(f"/api/games/{code}/join", json={"nickname": "Ola"})).status_code == 201
    assert (await guest.post(f"/api/games/{code}/join", json={"nickname": "ola"})).json()[
        "detail"
    ] == "nickname_taken"
    assert (await guest.post(f"/api/games/{code}/join", json={"nickname": "O"})).status_code == 422
    for c in (host, intruder, guest):
        await c.aclose()
