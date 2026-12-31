import asyncio
import contextlib

from app.game.modes.base import GameMode
from app.game.schemas import AnswerEvent, HostEvent
from app.game.state import GameState, nowMs

# spoznienie odpowiedzi tolerowane przez serwer (opoznienie sieci); pozniejsze sa odrzucane
GRACE_MS = 300


class GameError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


# zdarzenia silnika: wysylka widokow, snapshot, zapis do bazy (podmieniane w testach)
class Hooks:
    async def notify(self, game: GameState) -> None: ...
    async def snapshot(self, game: GameState) -> None: ...
    async def started(self, game: GameState) -> None: ...
    async def saveAnswers(self, game: GameState) -> None: ...
    async def saveEnd(self, game: GameState) -> None: ...
    async def kicked(self, game: GameState, playerId: str) -> None: ...


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@ Silnik @@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


# serwer jest zrodlem prawdy: fazy, czas, przyjmowanie odpowiedzi i punkty
class Engine:
    answerModel = AnswerEvent  # modele zdarzen z socketow
    hostModel = HostEvent
    joinLate = False  # dolaczanie po starcie gry

    def __init__(self, state: GameState, mode: GameMode | None, hooks: Hooks | None = None):
        self.state = state
        self.mode = mode
        self.hooks = hooks or Hooks()
        self.lock = asyncio.Lock()
        self.timer: asyncio.Task | None = None

    # zmiana stanu: snapshot (przy zmianie fazy) i wysylka widokow
    async def changed(self, snapshot: bool = True) -> None:
        self.state.lastActivity = nowMs()
        if snapshot:
            await self.hooks.snapshot(self.state)
        await self.hooks.notify(self.state)

    # @@@@@@@@@@@@@@ Czas pytania @@@@@@@@@@@@@@

    def cancelTimer(self) -> None:
        if self.timer and not self.timer.done() and self.timer is not asyncio.current_task():
            self.timer.cancel()
        self.timer = None

    def schedule(self) -> None:
        self.cancelTimer()
        g = self.state
        index, endsAt = g.index, g.endsAt

        async def wait():
            await asyncio.sleep(max(0, endsAt - nowMs()) / 1000)
            async with self.lock:
                if g.phase == "question" and g.index == index and not g.paused:
                    await self.endQuestion()

        self.timer = asyncio.create_task(wait())

    # @@@@@@@@@@@@@@ Fazy @@@@@@@@@@@@@@

    async def start(self) -> None:
        g = self.state
        if g.phase != "lobby":
            raise GameError("game_started")
        if not g.answering():
            raise GameError("no_players")
        if not g.questions:
            raise GameError("quiz_empty")
        self.mode.onStart(g)
        await self.hooks.started(g)
        await self.beginQuestion(0)

    async def beginQuestion(self, index: int) -> None:
        g = self.state
        g.phase, g.index = "question", index
        g.paused, g.remainingMs, g.pausedByHostLeave = False, None, False
        g.startedAtMs = nowMs()
        g.endsAt = g.startedAtMs + g.question["timeLimitS"] * 1000
        g.current()
        self.schedule()
        await self.changed()

    # koniec pytania (czas minal albo wszyscy odpowiedzieli): ocena hosta albo ujawnienie
    async def endQuestion(self) -> None:
        g = self.state
        self.cancelTimer()
        g.endsAt = None
        if self.mode.needsGrading(g):
            g.phase = "grading"
            await self.changed()
        else:
            await self.reveal()

    async def reveal(self) -> None:
        g = self.state
        self.mode.score(g)
        g.phase = "reveal"
        await self.hooks.saveAnswers(g)
        await self.changed()

    # dalej: ranking po pytaniu, kolejne pytanie albo koniec gry
    async def next(self) -> None:
        g = self.state
        last = g.index + 1 >= len(g.questions)
        if g.phase == "reveal" and g.cfg.leaderboardEach and not last:
            g.phase = "leaderboard"
            await self.changed()
        elif g.phase in ("reveal", "leaderboard"):
            await (self.finish() if last else self.beginQuestion(g.index + 1))
        else:
            raise GameError("wrong_phase")

    async def finish(self) -> None:
        g = self.state
        self.cancelTimer()
        g.phase, g.endsAt, g.paused = "finished", None, False
        await self.hooks.saveEnd(g)
        await self.changed()

    # @@@@@@@@@@@@@@ Odpowiedzi @@@@@@@@@@@@@@

    async def answer(self, playerId: str, ev: AnswerEvent) -> None:
        g = self.state
        p = g.players.get(playerId)
        now = nowMs()
        if not p or p.kicked or p not in g.answering():
            raise GameError("not_player")
        if g.phase != "question" or g.paused or not g.question or ev.questionKey != g.question["key"]:
            raise GameError("not_accepting")
        if now > (g.endsAt or 0) + GRACE_MS:
            raise GameError("too_late")
        if p.id in g.current():
            raise GameError("already_answered")
        g.current()[p.id] = self.mode.handleAnswer(g, p, ev, now - (g.startedAtMs or now))
        # wszyscy polaczeni odpowiedzieli: koniec pytania przed czasem
        waiting = [x for x in g.answering() if x.connected and x.id not in g.current()]
        if not waiting:
            await self.endQuestion()
        else:
            await self.changed(snapshot=False)

    # @@@@@@@@@@@@@@ Sterowanie hosta @@@@@@@@@@@@@@

    async def host(self, ev: HostEvent) -> None:
        g = self.state
        a = ev.action
        if a == "start":
            await self.start()
        elif a == "next":
            await self.next()
        elif a == "end":
            await self.finish()
        elif a == "pause":
            self.pause()
            await self.changed()
        elif a == "resume":
            self.resume()
            await self.changed()
        elif a == "addTime" and g.phase == "question" and ev.seconds:
            if g.paused:
                g.remainingMs = (g.remainingMs or 0) + ev.seconds * 1000
            else:
                g.endsAt = (g.endsAt or nowMs()) + ev.seconds * 1000
                self.schedule()
            await self.changed()
        elif a == "skip" and g.phase in ("question", "grading"):
            self.cancelTimer()
            g.skipped.append(g.index)
            g.answers.pop(str(g.index), None)
            g.phase, g.endsAt, g.paused = "reveal", None, False
            await self.changed()
        elif a == "adjust" and ev.playerId in g.players and ev.delta is not None:
            g.players[ev.playerId].score += ev.delta
            await self.changed()
        elif a == "kick" and ev.playerId in g.players:
            g.players[ev.playerId].kicked = True
            g.current().pop(ev.playerId, None)
            await self.hooks.kicked(g, ev.playerId)
            await self.changed()
        elif a == "grade" and g.phase == "grading" and ev.playerId in g.current() and ev.correct is not None:
            ans = g.current()[ev.playerId]
            ans.correct, ans.gradedBy = ev.correct, "host"
            await self.changed(snapshot=False)
        elif a == "finishGrading" and g.phase == "grading":
            await self.reveal()
        else:
            raise GameError("wrong_phase")

    def pause(self) -> None:
        g = self.state
        if g.paused:
            return
        g.paused = True
        if g.phase == "question" and g.endsAt:
            g.remainingMs = max(0, g.endsAt - nowMs())
            self.cancelTimer()

    def resume(self) -> None:
        g = self.state
        if not g.paused:
            return
        g.paused, g.pausedByHostLeave = False, False
        if g.phase == "question" and g.remainingMs is not None:
            now = nowMs()
            # czas odpowiedzi liczony bez przerwy: przesuwamy poczatek pytania
            elapsed = g.question["timeLimitS"] * 1000 - g.remainingMs
            g.startedAtMs = now - max(0, elapsed)
            g.endsAt, g.remainingMs = now + g.remainingMs, None
            self.schedule()

    # ostatnia karta hosta zamknieta w trakcie pytania: pauza (jesli wlaczona)
    def hostLeft(self) -> None:
        g = self.state
        if g.cfg.pauseOnHostLeave and g.phase == "question" and not g.paused:
            self.pause()
            g.pausedByHostLeave = True

    # po restarcie serwera: wznowienie odliczania albo zakonczenie pytania, ktorego czas minal
    async def restore(self) -> None:
        g = self.state
        if g.phase == "question" and not g.paused:
            if (g.endsAt or 0) <= nowMs():
                await self.endQuestion()
            else:
                self.schedule()

    async def close(self) -> None:
        if self.timer:
            self.timer.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await self.timer
