import json
import random
import uuid

import pytest

from app.game.engine import GameError
from app.game.jeopardy.engine import JeopardyEngine
from app.game.jeopardy.schemas import JeopardyCommand, JeopardyMove, JeopardySettings
from app.game.jeopardy.views import jeopardyView
from app.game.state import GameState, PlayerState
from tests.test_game_engine import FakeHooks, question

SECRET = ("Dobra odpowiedz", "Bo tak.")


# 2 kategorie po 2 pytania, wartosci 100 i 200; gracze a, b, c (host moze byc graczem h)
async def newGame(kind="single", tiles=4, **settings):
    questions = []
    for i in range(tiles):
        q = question(i, kind)
        questions.append({**q, "points": 100 * (i % 2 + 1), "category": f"K{i // 2}", "column": i // 2})
    g = GameState(
        id=str(uuid.uuid4()), code="123456", quizId=None, hostId="host", title="Quiz", mode="jeopardy",
        settings=JeopardySettings(**settings).model_dump(), questions=questions,
    )  # fmt: skip
    names = ["a", "b", "c"] + (["h"] if settings.get("hostPlays") else [])
    for n in names:
        g.players[n] = PlayerState(id=n, nickname=n, tokenHash=n, connected=True, isHost=n == "h")
    e = JeopardyEngine(g, FakeHooks())
    await e.changed()
    return e


async def cmd(e, action, **kw):
    await e.host(JeopardyCommand(action=action, **kw))


async def move(e, player, action, key="q0", good=None, odp=""):
    keys = [] if good is None else ["o0" if good else "o1"]
    await e.answer(player, JeopardyMove(action=action, questionKey=key, optionKeys=keys, odp=odp))


async def started(kind="single", **settings):
    e = await newGame(kind, **settings)
    await cmd(e, "start")
    await move(e, "a", "pick")
    return e


def scores(e):
    return {p.id: p.score for p in e.state.players.values()}


async def fails(code, coro):
    with pytest.raises(GameError) as ex:
        await coro
    assert ex.value.code == code


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@ Przebieg gry @@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


async def test_full_round_host_confirms_points():
    e = await newGame()
    await fails("wrong_phase", move(e, "a", "pick"))
    await cmd(e, "start")
    g = e.state
    assert g.phase == "board" and e.jp.turnId == "a"
    await fails("not_your_turn", move(e, "b", "pick"))
    await move(e, "a", "pick", "q1")
    assert g.phase == "question" and g.question["points"] == 200
    await move(e, "b", "answer", "q1", good=False)
    await move(e, "a", "answer", "q1", good=False)
    # odpowiedz mozna zmienic do zamkniecia
    await move(e, "b", "answer", "q1", good=True)
    assert g.phase == "question"
    await move(e, "c", "pass", "q1")
    assert g.phase == "judging" and scores(e) == {"a": 0, "b": 0, "c": 0}
    await cmd(e, "confirm")
    assert g.phase == "reveal" and scores(e) == {"a": -200, "b": 200, "c": 0}
    assert not e.hooks.saved
    await cmd(e, "next")
    assert g.phase == "board" and e.jp.turnId == "b" and e.hooks.saved == [1]
    await fails("tile_used", move(e, "b", "pick", "q1"))


async def test_game_ends_when_board_is_empty():
    e = await newGame(tiles=2, autoScore=True)
    await cmd(e, "start")
    for who, key in (("a", "q0"), ("b", "q1")):
        await move(e, who, "pick", key)
        for p in "abc":
            await move(e, p, "answer", key, good=p == who)
        # automat: od razu wynik
        assert e.state.phase == "reveal"
        await cmd(e, "next")
    assert e.state.phase == "finished" and scores(e) == {"a": 100, "b": 200, "c": 0}


async def test_opt_in_mode():
    e = await started(answerMode="optIn")
    await fails("opt_in_first", move(e, "b", "answer", good=True))
    await move(e, "b", "optIn")
    await move(e, "a", "answer", good=False)
    # glowny odpowiedzial, ale b jeszcze pisze; c sie nie zglosil i nie blokuje hosta
    assert e.state.phase == "question" and not e.ready()
    await move(e, "b", "answer", good=True)
    assert e.state.phase == "question" and e.ready()
    await cmd(e, "close")
    await cmd(e, "confirm")
    assert scores(e) == {"a": -100, "b": 100, "c": 0}


async def test_pass_mode_has_no_opt_in_and_empty_answers_refused():
    e = await started()
    await fails("wrong_phase", move(e, "b", "optIn"))
    await fails("empty_answer", move(e, "b", "answer"))
    await move(e, "b", "pass")
    await move(e, "b", "answer", good=True)  # zmiana zdania
    assert "b" in e.state.current() and not e.jp.passed


async def test_waits_for_main_but_not_for_disconnected_rest():
    e = await started()
    e.state.players["a"].connected = e.state.players["c"].connected = False
    await move(e, "b", "answer", good=True)
    assert e.state.phase == "question"
    await cmd(e, "skipPlayer")
    assert e.state.phase == "judging"


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@ Uprawnienia hosta @@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


async def test_judging_can_be_changed():
    e = await started()
    await move(e, "b", "answer", good=True)
    await cmd(e, "close")
    assert e.jp.awards == {"a": 0, "b": 100}
    # glowny odpowiedzial dobrze na glos: reszta juz nic nie dostaje
    await cmd(e, "judge", playerId="a", correct=True)
    assert e.jp.awards == {"a": 100, "b": 0}
    # host decyduje wbrew propozycji
    await cmd(e, "award", playerId="b", award="minus")
    await cmd(e, "confirm")
    assert scores(e) == {"a": 100, "b": -100, "c": 0}
    # poprawka po zatwierdzeniu nie nalicza punktow dwa razy
    await cmd(e, "reopen")
    assert scores(e) == {"a": 0, "b": 0, "c": 0}
    await cmd(e, "award", playerId="b", award="zero")
    await cmd(e, "confirm")
    assert scores(e) == {"a": 100, "b": 0, "c": 0}
    assert e.state.current()["a"].gradedBy == "host"
    await cmd(e, "adjust", playerId="c", delta=-50)
    assert scores(e)["c"] == -50


async def test_skip_main_leaves_question_for_the_rest():
    e = await started()
    await move(e, "a", "answer", good=False)
    await cmd(e, "skipPlayer")
    await fails("player_skipped", move(e, "a", "answer", good=True))
    await move(e, "b", "answer", good=False)
    await move(e, "c", "answer", good=True)
    await cmd(e, "confirm")
    assert scores(e) == {"a": 0, "b": -100, "c": 100}


async def test_skip_and_choose_on_board():
    e = await newGame()
    await cmd(e, "start")
    await cmd(e, "skipPlayer")
    assert e.jp.turnId == "b"
    await cmd(e, "setTurn", playerId="c")
    await cmd(e, "pick", questionKey="q3")
    assert e.jp.mainId == "c"
    # zwrot na plansze: ten sam gracz, pole znowu wolne
    await cmd(e, "returnTile")
    assert e.state.phase == "board" and e.jp.turnId == "c" and len(e.tilesLeft()) == 4
    await cmd(e, "pick", questionKey="q3")
    await cmd(e, "cancel")
    assert e.state.phase == "reveal" and e.jp.cancelled
    await cmd(e, "next")
    assert e.jp.turnId == "a" and len(e.tilesLeft()) == 3 and not e.hooks.saved
    assert scores(e) == {"a": 0, "b": 0, "c": 0}


async def test_rules_change_from_next_question():
    e = await started()
    await cmd(e, "settings", settings=JeopardySettings(penaltyPct=0, hostPlays=True, maxPlayers=2))
    assert e.state.cfg.hostPlays is False and e.state.cfg.maxPlayers == 16
    for p in "abc":
        await move(e, p, "answer", good=False)
    await cmd(e, "confirm")
    assert scores(e)["a"] == -100
    await cmd(e, "next")
    await move(e, "b", "pick", "q1")
    for p in "abc":
        await move(e, p, "answer", "q1", good=False)
    await cmd(e, "confirm")
    assert scores(e)["b"] == -100


async def test_timer_is_only_decoration():
    e = await started(timerS=5)
    e.state.endsAt -= 60_000
    await move(e, "b", "answer", good=True)
    assert e.state.phase == "question" and e.timer is None
    await cmd(e, "timerRestart")
    await cmd(e, "timerStop")
    assert e.state.endsAt is None and 0 < e.state.remainingMs <= 5000
    await cmd(e, "timerStart")
    assert e.state.endsAt and e.state.remainingMs is None
    off = await started(timerOn=False)
    assert off.state.endsAt is None and jeopardyView(off.state).timerS == 0


async def test_order_and_kick():
    e = await newGame()
    await cmd(e, "order", playerIds=["c", "a", "b"])
    await fails("order_changed", cmd(e, "order", playerIds=["c", "a"]))
    await cmd(e, "start")
    assert e.jp.turnId == "c"
    await cmd(e, "kick", playerId="c")
    assert e.jp.turnId == "a" and e.jp.order == ["a", "b"]
    await move(e, "a", "pick")
    await move(e, "b", "answer", good=True)
    # wyrzucony glowny: pytanie dla reszty, potem kolej idzie dalej
    await cmd(e, "kick", playerId="a")
    assert e.state.phase == "judging"
    await cmd(e, "confirm")
    await cmd(e, "next")
    assert e.jp.turnId == "b" and scores(e)["b"] == 100
    random.seed(1)
    await cmd(e, "shuffleOrder")
    assert e.jp.order == ["b"]


async def test_late_player_goes_last():
    e = await started()
    e.state.players["d"] = PlayerState(id="d", nickname="d", tokenHash="d", connected=True)
    await e.changed()
    assert e.jp.order == ["a", "b", "c", "d"]
    await move(e, "d", "answer", good=True)


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@ Widoki @@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


async def test_answers_stay_secret_until_closed():
    e = await started("open", hostPlays=True)
    g = e.state
    await move(e, "b", "answer", odp="Krakow")

    def views():
        return [
            jeopardyView(g, "a"),
            jeopardyView(g, "h", True),
            jeopardyView(g),
            jeopardyView(g, None, True),
        ]

    for v in views():
        raw = v.model_dump_json()
        assert "Krakow" not in raw and "Warszawa" not in raw and "Bo tak." not in raw and v.reveal is None
        assert next(p.move for p in v.players if p.id == "b") == "answered"
    assert jeopardyView(g, "b").me.answer.odp == "Krakow"
    await cmd(e, "close")
    player, host, screen, _ = views()
    # po zamknieciu poprawna odpowiedz i odpowiedzi graczy widzi tylko host
    assert player.reveal is None and screen.reveal is None and "Krakow" not in player.model_dump_json()
    assert host.reveal.accepted == ["Warszawa"] and [r.playerId for r in host.host.rows] == ["a", "b"]
    await cmd(e, "confirm")
    player = views()[0]
    assert player.reveal.accepted and player.results[1].odp == "Krakow" and player.host is None


async def test_snapshot_round_trip():
    e = await started()
    await move(e, "b", "answer", good=True)
    state = GameState.fromDict(json.loads(json.dumps(e.state.toDict())))
    back = JeopardyEngine(state, FakeHooks())
    await back.restore()
    assert back.jp == e.jp and state.phase == "question"
    await cmd(back, "close")
    await cmd(back, "confirm")
    assert back.state.players["b"].score == 100


async def test_match_counts_only_good_or_bad():
    e = await started()
    q = e.state.question
    q.update(type="match", buckets=["X", "Y"], matchScoring="perItem", maxErrors=0, penalty=25)
    q["options"] = [{**o, "bucket": i, "isCorrect": False} for i, o in enumerate(q["options"])]
    await e.answer("b", JeopardyMove(action="answer", questionKey="q0", matches={"o0": 0, "o1": 0}))
    assert e.state.current()["b"].correct is False
    await e.answer("b", JeopardyMove(action="answer", questionKey="q0", matches={"o0": 0, "o1": 1}))
    await cmd(e, "close")
    assert e.jp.awards["b"] == 100
