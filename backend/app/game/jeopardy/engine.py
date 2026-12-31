import random

from app.game.answers import readAnswer
from app.game.engine import Engine, GameError, Hooks
from app.game.jeopardy.commands import HostCommands
from app.game.jeopardy.rules import Entry, award
from app.game.jeopardy.schemas import JeopardyCommand, JeopardyMove, JeopardySettings
from app.game.jeopardy.state import JeopardyState
from app.game.state import GameState, PlayerState, nowMs

# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$
# $$$$$$$$$$$ Silnik Jeopardy $$$$$$$$$$$$
# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$


# fazy: lobby -> board (wybor) -> question (wszyscy odpowiadaja) -> judging -> reveal -> board ... -> finished
# czas niczego nie konczy: licznik jest tylko do ogladania
class JeopardyEngine(HostCommands, Engine):
    answerModel = JeopardyMove
    hostModel = JeopardyCommand
    joinLate = True

    def __init__(self, state: GameState, hooks: Hooks | None = None):
        super().__init__(state, None, hooks)
        state.jeopardy = state.jeopardy or JeopardyState()

    @property
    def jp(self) -> JeopardyState:
        return self.state.jeopardy

    @property
    def rules(self) -> JeopardySettings:
        return JeopardySettings(**self.jp.rules)

    # kolejka zawsze zgodna z lista graczy: nowi na koniec, wyrzuceni znikaja
    async def changed(self, snapshot: bool = True) -> None:
        active = [p.id for p in self.state.answering()]
        self.jp.order = [p for p in self.jp.order if p in active]
        self.jp.order += [p for p in active if p not in self.jp.order]
        if self.state.phase == "board" and self.jp.turnId not in self.jp.order:
            self.jp.turnId = self.nextAfter(None)
        await super().changed(snapshot)

    async def restore(self) -> None:
        pass  # brak odliczania po stronie serwera

    # rozlaczenie hosta nie zatrzymuje gry: nic nie dzieje sie samo
    def hostLeft(self) -> None:
        for p in self.state.players.values():
            if p.isHost:
                p.connected = False

    # $$$$$$$$$$$$$$ Kolej $$$$$$$$$$$$$$

    def nextAfter(self, playerId: str | None) -> str | None:
        order = self.jp.order
        if not order:
            return None
        return order[(order.index(playerId) + 1) % len(order)] if playerId in order else order[0]

    def tilesLeft(self) -> list[int]:
        return [i for i in range(len(self.state.questions)) if i not in self.jp.used]

    # $$$$$$$$$$$$$$ Pytanie $$$$$$$$$$$$$$

    async def pick(self, playerId: str | None, key: str | None) -> None:
        g, jp = self.state, self.jp
        index = next((i for i in self.tilesLeft() if g.questions[i]["key"] == key), None)
        if index is None:
            raise GameError("tile_used")
        if playerId is None:
            raise GameError("no_players")
        jp.clearQuestion()
        jp.mainId, jp.rules = playerId, dict(g.settings)
        g.phase, g.index = "question", index
        g.answers.pop(str(index), None)
        g.startedAtMs = nowMs()
        self.setTimer(g.cfg.timerS * 1000 if g.cfg.timerOn else None)
        await self.changed()

    def setTimer(self, ms: int | None) -> None:
        g = self.state
        g.endsAt = nowMs() + ms if ms is not None else None
        g.remainingMs = None

    def decided(self, playerId: str) -> bool:
        return playerId in self.state.current() or playerId in self.jp.passed

    def mainDone(self) -> bool:
        jp = self.jp
        return jp.mainSkipped or jp.mainId not in jp.order or self.decided(jp.mainId)

    # wszyscy polaczeni zdecydowali; na glownego czekamy zawsze (rozlaczonego pomija host)
    def allDone(self) -> bool:
        rest = [p for p in self.state.answering() if p.connected and p.id != self.jp.mainId]
        return self.mainDone() and all(self.decided(p.id) for p in rest)

    # host moze spokojnie zamknac: glowny i zgloszeni maja juz odpowiedzi
    def ready(self) -> bool:
        return self.mainDone() and all(self.decided(p) for p in self.jp.declared if p in self.jp.order)

    # koniec odpowiadania: propozycja punktow; automat od razu ja zatwierdza
    async def closeAnswers(self) -> None:
        g = self.state
        self.setTimer(None)
        g.phase = "judging"
        self.propose()
        if self.rules.autoScore:
            await self.confirm()
        else:
            await self.changed()

    # odpowiedzi do oceny; glowny jest zawsze (mogl odpowiedziec na glos), chyba ze pominiety
    def entries(self) -> dict[str, Entry]:
        jp = self.jp
        out = {p: Entry(p, a.correct, a.ms) for p, a in self.state.current().items() if p in jp.order}
        if jp.mainId in jp.order and not jp.mainSkipped:
            out.setdefault(jp.mainId, Entry(jp.mainId, None))
        return out

    def propose(self) -> None:
        r, value = self.rules, self.state.question["points"]
        self.jp.awards = award(
            value, r.penaltyPct, r.stealOrder, self.jp.order, self.jp.mainId or "", self.entries()
        )

    # zatwierdzenie: punkty trafiaja do wynikow
    async def confirm(self) -> None:
        g = self.state
        self.applyAwards(1)
        for a in g.current().values():
            a.points = self.jp.awards.get(a.playerId, 0)
        self.markUsed()
        g.phase = "reveal"
        await self.changed()

    def markUsed(self) -> None:
        if self.state.index not in self.jp.used:
            self.jp.used.append(self.state.index)

    def applyAwards(self, sign: int) -> None:
        for pid, points in self.jp.awards.items():
            if pid in self.state.players:
                self.state.players[pid].score += sign * points

    # odpowiedzi trafiaja do bazy dopiero przy wyjsciu z wyniku (host moze poprawic ocene)
    async def saveResult(self) -> None:
        if self.state.phase == "reveal" and not self.jp.cancelled:
            await self.hooks.saveAnswers(self.state)

    async def next(self) -> None:
        g, jp = self.state, self.jp
        if g.phase != "reveal":
            raise GameError("wrong_phase")
        await self.saveResult()
        jp.turnId = self.nextAfter(jp.turnId)
        if self.tilesLeft():
            jp.clearQuestion()
            g.phase, g.index = "board", -1
            await self.changed()
        else:
            await self.finish()

    async def finish(self) -> None:
        await self.saveResult()
        self.jp.clearQuestion()
        self.state.index, self.state.remainingMs = -1, None
        await super().finish()

    # $$$$$$$$$$$$$$ Ruchy graczy $$$$$$$$$$$$$$

    async def answer(self, playerId: str, ev: JeopardyMove) -> None:
        g = self.state
        p = g.players.get(playerId)
        if not p or p not in g.answering():
            raise GameError("not_player")
        if ev.action == "pick":
            if g.phase != "board":
                raise GameError("wrong_phase")
            if playerId != self.jp.turnId:
                raise GameError("not_your_turn")
            await self.pick(playerId, ev.questionKey)
            return
        if g.phase != "question" or ev.questionKey != g.question["key"]:
            raise GameError("not_accepting")
        if playerId == self.jp.mainId and self.jp.mainSkipped:
            raise GameError("player_skipped")
        self.move(p, ev)
        if self.allDone():
            await self.closeAnswers()
        else:
            await self.changed()

    # zgloszenie, rezygnacja albo odpowiedz; do zamkniecia kazdy moze zmienic zdanie
    def move(self, p: PlayerState, ev: JeopardyMove) -> None:
        g, jp = self.state, self.jp
        optIn = self.rules.answerMode == "optIn" and p.id != jp.mainId
        if ev.action == "optIn":
            if not optIn:
                raise GameError("wrong_phase")
            if p.id not in jp.declared:
                jp.declared.append(p.id)
        elif ev.action == "pass":
            g.current().pop(p.id, None)
            if p.id in jp.declared:
                jp.declared.remove(p.id)
            if p.id not in jp.passed:
                jp.passed.append(p.id)
            return
        else:
            if optIn and p.id not in jp.declared:
                raise GameError("opt_in_first")
            if not (ev.optionKeys or ev.odp.strip() or ev.matches):
                raise GameError("empty_answer")
            g.current()[p.id] = readAnswer(g.question, p.id, ev, nowMs() - (g.startedAtMs or nowMs()))
        if p.id in jp.passed:
            jp.passed.remove(p.id)

    async def start(self) -> None:
        g = self.state
        if g.phase != "lobby":
            raise GameError("game_started")
        if not g.answering():
            raise GameError("no_players")
        await self.hooks.started(g)
        g.phase, g.index = "board", -1
        self.jp.turnId = self.jp.order[0]
        await self.changed()

    def shuffleOrder(self) -> None:
        random.shuffle(self.jp.order)
