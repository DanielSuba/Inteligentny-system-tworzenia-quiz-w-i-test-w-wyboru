"""Test obciazeniowy gry: host + N botow (python-socketio) gra caly quiz i mierzy opoznienia.

Uzycie (backend musi dzialac):
    python -m uv run python scripts/bots.py --email tester@example.com --password ... [--bots 16]

Skrypt tworzy tymczasowy quiz z pytaniami, gre i na koniec usuwa quiz.
Mierzy: opoznienie dostarczenia stanu (od zbudowania widoku na serwerze do odbioru, z poprawka zegara)
i czas potwierdzenia odpowiedzi (wyslanie -> ack).
"""

import argparse
import asyncio
import random
import statistics
import time

import httpx
import socketio

QUESTIONS = 5


def pct(values: list[float], p: float) -> float:
    if not values:
        return float("nan")
    s = sorted(values)
    return s[min(len(s) - 1, int(round(p / 100 * (len(s) - 1))))]


class Bot:
    def __init__(self, base: str, code: str, token: str, name: str, results: dict):
        self.base, self.code, self.token, self.name = base, code, token, name
        self.sio = socketio.AsyncClient(reconnection=False)
        self.offset = 0.0
        self.results = results
        self.answered: set[str] = set()
        self.done = asyncio.Event()
        self.sio.on("state", self.onState)

    async def connect(self):
        await self.sio.connect(
            self.base,
            socketio_path="/ws/socket.io",
            auth={"code": self.code, "token": self.token},
            transports=["websocket"],
        )
        best = (float("inf"), 0.0)
        for _ in range(3):
            t0 = time.time() * 1000
            res = await self.sio.call("time", {})
            t1 = time.time() * 1000
            if t1 - t0 < best[0]:
                best = (t1 - t0, res["serverNow"] - (t0 + t1) / 2)
        self.offset = best[1]

    # kazdy widok: opoznienie od serwera; nowe pytanie -> odpowiedz po losowej chwili
    async def onState(self, view):
        self.results["state"].append(time.time() * 1000 + self.offset - view["serverNow"])
        q = view.get("question")
        if view["phase"] == "question" and q and q["key"] not in self.answered:
            self.answered.add(q["key"])
            asyncio.create_task(self.answer(q))
        if view["phase"] == "finished":
            self.done.set()

    async def answer(self, q):
        await asyncio.sleep(random.uniform(0.3, 3.0))
        body = {"questionKey": q["key"], "optionKeys": [random.choice(q["options"])["key"]], "odp": ""}
        t0 = time.perf_counter()
        ack = await self.sio.call("answer", body)
        self.results["ack"].append((time.perf_counter() - t0) * 1000)
        if not ack.get("ok"):
            self.results["errors"].append(ack.get("error"))


async def main(args):
    results = {"state": [], "ack": [], "errors": []}
    async with httpx.AsyncClient(base_url=args.base, timeout=30) as http:
        await http.get("/api/health")
        http.headers["X-CSRF-Token"] = http.cookies.get("qf_csrf", "")
        r = await http.post("/api/auth/login", json={"email": args.email, "password": args.password})
        r.raise_for_status()
        quiz = (await http.post("/api/quizzes", json={"title": "Boty (test obciazeniowy)"})).json()
        for i in range(QUESTIONS):
            opts = [{"text": f"Odpowiedz {j}", "isCorrect": j == 0} for j in range(4)]
            await http.post(
                f"/api/quizzes/{quiz['id']}/questions",
                json={"type": "single", "text": f"Pytanie {i}?", "options": opts},
            )
        try:
            game = (
                await http.post(
                    "/api/games",
                    json={"quizId": quiz["id"], "settings": {"timeLimitS": 10, "leaderboardEach": True}},
                )
            ).json()
            code = game["code"]
            host = socketio.AsyncClient(reconnection=False)
            cookie = "; ".join(f"{k}={v}" for k, v in http.cookies.items())
            await host.connect(
                args.base,
                socketio_path="/ws/socket.io",
                auth={"code": code, "host": True},
                headers={"Cookie": cookie},
                transports=["websocket"],
            )

            bots = []
            for i in range(args.bots):
                async with httpx.AsyncClient(base_url=args.base, timeout=30) as g:
                    await g.get("/api/health")
                    g.headers["X-CSRF-Token"] = g.cookies.get("qf_csrf", "")
                    j = (await g.post(f"/api/games/{code}/join", json={"nickname": f"bot{i:02d}"})).json()
                bots.append(Bot(args.base, code, j["playerToken"], f"bot{i:02d}", results))
            await asyncio.gather(*(b.connect() for b in bots))
            print(f"gra {code}: polaczonych botow {len(bots)}")

            started = time.perf_counter()
            await host.call("host", {"action": "start"})
            # host przechodzi dalej po ujawnieniu i rankingu, az do konca gry
            while not all(b.done.is_set() for b in bots):
                await asyncio.sleep(1.0)
                await host.call("host", {"action": "next"})
            took = time.perf_counter() - started
            await asyncio.gather(*(b.sio.disconnect() for b in bots))
            await host.disconnect()
        finally:
            await http.delete(f"/api/quizzes/{quiz['id']}")

    st, ack = results["state"], results["ack"]
    errors = results["errors"] or "brak"
    print(f"czas gry: {took:.1f} s, widokow: {len(st)}, odpowiedzi: {len(ack)}, bledy: {errors}")
    print(f"dostarczenie stanu [ms]: p50 {pct(st, 50):.1f}  p95 {pct(st, 95):.1f}  max {max(st):.1f}")
    mean = statistics.mean(ack)
    print(f"potwierdzenie odpowiedzi [ms]: p50 {pct(ack, 50):.1f}  p95 {pct(ack, 95):.1f}  sr {mean:.1f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8000")
    ap.add_argument("--email", required=True)
    ap.add_argument("--password", required=True)
    ap.add_argument("--bots", type=int, default=16)
    asyncio.run(main(ap.parse_args()))
