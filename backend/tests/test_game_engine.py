import asyncio
import json
import uuid

import pytest

from app.game import state as stateMod
from app.game.engine import Engine, GameError, Hooks
from app.game.modes.kahoot import KahootMode, points, streakBonus
from app.game.schemas import AnswerEvent, GameSettings, HostEvent
from app.game.state import GameState, PlayerState
from app.game.views import gameView


def opt(text, good=False):
    i = str(uuid.uuid4())
    return {"id": i, "sourceId": i, "text": text, "isCorrect": good}


def question(i, kind="single", limit=10):
    base = {
        "id": str(uuid.uuid4()),
        "type": kind,
        "text": f"Pytanie {i}?",
        "explanation": "Bo tak.",
        "media": None,
        "accepted": ["Warszawa"] if kind == "open" else [],
        "fuzzyThreshold": 85,
        "caseSensitive": False,
        "ignoreAccents": True,
        "key": f"q{i}",
        "timeLimitS": limit,
        "points": 1000,
    }
    base["sourceId"] = base["id"]
    opts = [] if kind == "open" else [opt("Dobra", True), opt("Zla")]
    base["options"] = [{**o, "key": f"o{j}"} for j, o in enumerate(opts)]
    return base


class FakeHooks(Hooks):
    def __init__(self):
        self.saved, self.snaps, self.notified = [], 0, 0

    async def notify(self, game):
        self.notified += 1

    async def snapshot(self, game):
        self.snaps += 1

    async def saveAnswers(self, game):
        self.saved.append(game.index)


def makeGame(questions=None, **settings) -> tuple[Engine, FakeHooks]:
    g = GameState(
        id=str(uuid.uuid4()),
        code="123456",
        quizId=None,
        hostId="host",
        title="Test",
        mode="kahoot",
        settings=GameSettings(**settings).model_dump(),
        questions=questions or [question(0), question(1)],
    )
    for n in ("Ola", "Ala"):
        p = PlayerState(id=n, nickname=n, tokenHash=n, connected=True)
        g.players[p.id] = p
    hooks = FakeHooks()
    return Engine(g, KahootMode(), hooks), hooks


def good(e: Engine) -> AnswerEvent:
    q = e.state.question
    return AnswerEvent(questionKey=q["key"], optionKeys=[o["key"] for o in q["options"] if o["isCorrect"]])


def bad(e: Engine) -> AnswerEvent:
    q = e.state.question
    return AnswerEvent(
        questionKey=q["key"], optionKeys=[o["key"] for o in q["options"] if not o["isCorrect"]]
    )


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@ Punkty @@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


def test_points_speed_and_streak():
    assert points(1000, 0, 10000, True) == 1000
    assert points(1000, 10000, 10000, True) == 500
    assert points(1000, 5000, 10000, False) == 1000
    assert [streakBonus(1000, s) for s in (1, 2, 3, 6, 9)] == [0, 100, 200, 500, 500]


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@ Fazy @@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


async def test_full_game_flow_and_scores():
    e, hooks = makeGame()
    await e.start()
    g = e.state
    assert g.phase == "question" and g.index == 0
    await e.answer("Ola", good(e))
    assert g.phase == "question"  # Ala jeszcze nie odpowiedziala
    with pytest.raises(GameError, match="already_answered"):
        await e.answer("Ola", good(e))
    await e.answer("Ala", bad(e))
    # wszyscy odpowiedzieli: koniec przed czasem, ujawnienie i zapis
    assert g.phase == "reveal" and hooks.saved == [0]
    assert g.players["Ola"].score > 900 and g.players["Ala"].score == 0
    await e.next()
    assert g.phase == "leaderboard"
    await e.next()
    assert g.phase == "question" and g.index == 1
    await e.answer("Ola", good(e))
    await e.answer("Ala", good(e))
    # seria: druga dobra odpowiedz Oli dostaje bonus
    assert g.current()["Ola"].points - g.current()["Ala"].points >= 90
    assert g.players["Ola"].streak == 2
    await e.next()  # ostatnie pytanie: bez rankingu, od razu koniec
    assert g.phase == "finished"
    await e.close()


async def test_late_answer_rejected_and_timer_ends_question(monkeypatch):
    e, _ = makeGame([question(0, limit=5)])
    await e.start()
    g = e.state
    g.endsAt = stateMod.nowMs() - 1000  # czas minal (z zapasem ponad tolerancje)
    with pytest.raises(GameError, match="too_late"):
        await e.answer("Ola", good(e))
    # krotki czas: pytanie konczy sie samo po uplywie
    g.endsAt = stateMod.nowMs() + 50
    e.schedule()
    await asyncio.sleep(0.2)
    assert g.phase == "reveal"
    await e.close()


async def test_pause_add_time_skip_kick():
    e, _ = makeGame()
    await e.start()
    g = e.state
    await e.host(HostEvent(action="pause"))
    assert g.paused and g.remainingMs is not None
    with pytest.raises(GameError, match="not_accepting"):
        await e.answer("Ola", good(e))
    await e.host(HostEvent(action="addTime", seconds=10))
    left = g.remainingMs
    await e.host(HostEvent(action="resume"))
    assert not g.paused and g.endsAt - stateMod.nowMs() > left - 500
    await e.host(HostEvent(action="kick", playerId="Ala"))
    assert g.players["Ala"].kicked
    await e.host(HostEvent(action="adjust", playerId="Ola", delta=50))
    assert g.players["Ola"].score == 50
    await e.host(HostEvent(action="skip"))
    assert g.phase == "reveal" and 0 in g.skipped and gameView(g, "Ola").reveal is None
    assert gameView(g, "Ola").me.lastCorrect is None  # bez "Zle" po pominieciu
    await e.close()


async def test_host_grading_for_open_questions():
    e, hooks = makeGame([question(0, kind="open")], openGrading="host")
    await e.start()
    g = e.state
    await e.answer("Ola", AnswerEvent(questionKey="q0", odp="Warszawa"))
    await e.answer("Ala", AnswerEvent(questionKey="q0", odp="Stolica"))
    assert g.phase == "grading"
    rows = gameView(g, isHost=True).host.grading
    assert {r.nickname: r.correct for r in rows} == {"Ola": True, "Ala": False}
    await e.host(HostEvent(action="grade", playerId="Ala", correct=True))
    await e.host(HostEvent(action="finishGrading"))
    assert g.phase == "reveal" and g.players["Ala"].score > 0 and g.current()["Ala"].gradedBy == "host"
    await e.close()


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@ Tajnosc i snapshot @@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


async def test_views_hide_answers_until_reveal():
    e, _ = makeGame(display="shared_screen", hostPlays=True)
    g = e.state
    g.players["host"] = PlayerState(id="host", nickname="Host", tokenHash="h", isHost=True, connected=True)
    await e.start()
    player = gameView(g, "Ola")
    dumped = json.dumps(player.model_dump(mode="json"))
    assert player.reveal is None and "isCorrect" not in dumped and "correctKeys" not in dumped
    # wspolny ekran: telefon dostaje tylko klucze opcji, bez tresci
    assert player.question.text is None and all(o.text is None for o in player.question.options)
    # host, ktory gra, nie dostaje klucza odpowiedzi przed ujawnieniem
    hostV = gameView(g, "host", isHost=True)
    assert hostV.host.answerKey is None and hostV.reveal is None and hostV.question.text
    for pid in ("Ola", "Ala", "host"):
        await e.answer(pid, good(e))
    assert gameView(g, "Ola").reveal.correctKeys == ["o0"]
    await e.close()


async def test_snapshot_roundtrip_and_restore_after_restart():
    e, _ = makeGame()
    await e.start()
    await e.answer("Ola", good(e))
    snap = json.loads(json.dumps(e.state.toDict()))
    await e.close()
    # restart: czas pytania minal w trakcie przerwy -> ujawnienie z zapisana odpowiedzia
    snap["endsAt"] = stateMod.nowMs() - 1
    restored = GameState.fromDict(snap)
    assert restored.players["Ola"].connected is False and "Ola" in restored.current()
    e2 = Engine(restored, KahootMode(), FakeHooks())
    await e2.restore()
    assert restored.phase == "reveal" and restored.players["Ola"].score > 0
    await e2.close()
