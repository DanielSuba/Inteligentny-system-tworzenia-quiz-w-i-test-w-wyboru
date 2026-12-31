from app.game.engine import GameError
from app.game.jeopardy.rules import handPenalty
from app.game.jeopardy.schemas import JeopardyCommand, JeopardySettings
from app.game.state import AnswerState, nowMs

# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$
# $$$$$$$$$$$ Polecenia hosta $$$$$$$$$$$$
# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$


# czesc silnika Jeopardy: kazde polecenie to metoda c_<akcja>; False = nie w tej fazie
class HostCommands:
    async def host(self, ev: JeopardyCommand) -> None:
        if await getattr(self, f"c_{ev.action}")(ev) is False:
            raise GameError("wrong_phase")

    # faza odpowiadania albo oceny
    def inQuestion(self) -> bool:
        return self.state.phase in ("question", "judging")

    async def c_start(self, ev):
        await self.start()

    async def c_next(self, ev):
        await self.next()

    async def c_end(self, ev):
        await self.finish()

    # $$$$$$$$$$$$$$ Kolej i plansza $$$$$$$$$$$$$$

    # pole wybrane za gracza, ktorego jest kolej
    async def c_pick(self, ev):
        if self.state.phase != "board":
            return False
        await self.pick(self.jp.turnId, ev.questionKey)

    # pominiecie: przy wyborze nastepny w kole, przy odpowiadaniu pytanie zostaje dla reszty
    async def c_skipPlayer(self, ev):
        g, jp = self.state, self.jp
        if g.phase == "board":
            jp.turnId = self.nextAfter(jp.turnId)
            await self.changed()
        elif g.phase == "question" and not jp.mainSkipped:
            jp.mainSkipped = True
            g.current().pop(jp.mainId, None)
            await (self.closeAnswers() if self.allDone() else self.changed())
        else:
            return False

    async def c_setTurn(self, ev):
        if self.state.phase != "board" or ev.playerId not in self.jp.order:
            return False
        self.jp.turnId = ev.playerId
        await self.changed()

    async def c_order(self, ev):
        if sorted(ev.playerIds or []) != sorted(self.jp.order):
            raise GameError("order_changed")  # ktos dolaczyl albo wyszedl w miedzyczasie
        self.jp.order = list(ev.playerIds)
        await self.changed()

    async def c_shuffleOrder(self, ev):
        self.shuffleOrder()
        await self.changed()

    # $$$$$$$$$$$$$$ Ocena $$$$$$$$$$$$$$

    async def c_close(self, ev):
        if self.state.phase != "question":
            return False
        await self.closeAnswers()

    # dobrze/zle (takze odpowiedz na glos): propozycja punktow liczy sie od nowa
    async def c_judge(self, ev):
        g = self.state
        if g.phase != "judging" or ev.correct is None or ev.playerId not in self.jp.awards:
            return False
        a = g.current().setdefault(ev.playerId, AnswerState(playerId=ev.playerId))
        a.correct, a.gradedBy = ev.correct, "host"
        self.propose()
        await self.changed()

    # punkty jednego gracza niezaleznie od propozycji
    async def c_award(self, ev):
        if self.state.phase != "judging" or ev.award is None or ev.playerId not in self.jp.awards:
            return False
        value = self.state.question["points"]
        minus = -handPenalty(value, self.rules.penaltyPct)
        self.jp.awards[ev.playerId] = {"plus": value, "zero": 0, "minus": minus}[ev.award]
        await self.changed()

    async def c_confirm(self, ev):
        if self.state.phase != "judging":
            return False
        await self.confirm()

    # poprawka oceny po zatwierdzeniu: punkty wracaja, host ocenia jeszcze raz
    async def c_reopen(self, ev):
        if self.state.phase != "reveal" or self.jp.cancelled:
            return False
        self.applyAwards(-1)
        self.state.phase = "judging"
        await self.changed()

    # pytanie bez punktow (pole zuzyte)
    async def c_cancel(self, ev):
        if not self.inQuestion():
            return False
        self.jp.awards, self.jp.cancelled = {}, True
        self.state.answers.pop(str(self.state.index), None)
        self.setTimer(None)
        self.markUsed()
        self.state.phase = "reveal"
        await self.changed()

    # pole wraca na plansze, ten sam gracz wybiera jeszcze raz
    async def c_returnTile(self, ev):
        g = self.state
        if not self.inQuestion():
            return False
        g.answers.pop(str(g.index), None)
        self.jp.clearQuestion()
        self.setTimer(None)
        g.phase, g.index = "board", -1
        await self.changed()

    # $$$$$$$$$$$$$$ Licznik $$$$$$$$$$$$$$

    async def c_timerStop(self, ev):
        g = self.state
        if g.phase != "question" or g.endsAt is None:
            return False
        g.remainingMs, g.endsAt = max(0, g.endsAt - nowMs()), None
        await self.changed()

    async def c_timerStart(self, ev):
        if self.state.phase != "question" or self.state.remainingMs is None:
            return False
        self.setTimer(self.state.remainingMs)
        await self.changed()

    async def c_timerRestart(self, ev):
        if self.state.phase != "question":
            return False
        self.setTimer(self.rules.timerS * 1000)
        await self.changed()

    # $$$$$$$$$$$$$$ Zasady i gracze $$$$$$$$$$$$$$

    # nowe zasady dzialaja od nastepnego pytania; udzial hosta i limit graczy zostaja bez zmian
    async def c_settings(self, ev):
        g = self.state
        if not ev.settings or g.phase == "finished":
            return False
        keep = JeopardySettings(**g.settings)
        g.settings = ev.settings.model_copy(
            update={"hostPlays": keep.hostPlays, "maxPlayers": keep.maxPlayers}
        ).model_dump()
        await self.changed()

    async def c_adjust(self, ev):
        p = self.state.players.get(ev.playerId or "")
        if not p or p.kicked or ev.delta is None:
            return False
        p.score += ev.delta
        await self.changed()

    async def c_kick(self, ev):
        g, jp = self.state, self.jp
        p = g.players.get(ev.playerId or "")
        if not p or p.isHost or p.kicked:
            return False
        if jp.turnId == p.id:
            # przy pytaniu kolej przechodzi przy "Dalej", wiec tu cofamy sie do poprzednika
            order = jp.order
            before = order[order.index(p.id) - 1] if p.id in order else None
            nextId = self.nextAfter(p.id) if g.phase == "board" else before
            jp.turnId = nextId if nextId != p.id else None
        p.kicked = True
        g.current().pop(p.id, None)
        jp.awards.pop(p.id, None)
        if p.id in jp.passed:
            jp.passed.remove(p.id)
        await self.hooks.kicked(g, p.id)
        await self.changed()
        if g.phase == "question" and g.answering() and self.allDone():
            await self.closeAnswers()
