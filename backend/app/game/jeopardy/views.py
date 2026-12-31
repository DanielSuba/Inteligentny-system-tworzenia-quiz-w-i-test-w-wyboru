from app.game.jeopardy.rules import handPenalty
from app.game.jeopardy.schemas import (
    JeopardyHost,
    JeopardyMe,
    JeopardyView,
    ViewCategory,
    ViewResult,
    ViewSeat,
    ViewTile,
)
from app.game.schemas import AnswerEvent
from app.game.state import AnswerState, GameState, nowMs
from app.game.views import questionBody, ranking, revealBody


# odpowiedz gracza slowami: tresc opcji, wpisany tekst albo "element -> wiadro"
def describe(q: dict, a: AnswerState | None) -> str:
    if not a:
        return ""
    if q["type"] == "match":
        text = {o["key"]: o["text"] for o in q["options"]}
        n = len(q["buckets"])
        return ", ".join(f"{text[k]} → {q['buckets'][b]}" for k, b in a.matches.items() if 0 <= b < n)
    if q["type"] == "open":
        return a.odp
    return ", ".join(o["text"] for o in q["options"] if o["key"] in a.optionKeys)


def categories(game: GameState) -> list[ViewCategory]:
    out: dict[int, ViewCategory] = {}
    for i, q in enumerate(game.questions):
        c = out.setdefault(q["column"], ViewCategory(name=q["category"], tiles=[]))
        c.tiles.append(ViewTile(key=q["key"], value=q["points"], done=i in game.jeopardy.used))
    return list(out.values())


def moveOf(game: GameState, playerId: str) -> str:
    jp = game.jeopardy
    if game.index < 0:
        return "none"
    if playerId == jp.mainId and jp.mainSkipped:
        return "skipped"
    if playerId in game.current():
        return "answered"
    if playerId in jp.passed:
        return "passed"
    return "declared" if playerId in jp.declared else "none"


# odpowiedzi i punkty: najpierw glowny, potem reszta w kolejce
def results(game: GameState) -> list[ViewResult]:
    jp, q = game.jeopardy, game.question
    ids = sorted(jp.awards, key=lambda p: (p != jp.mainId, jp.order.index(p) if p in jp.order else 99))
    out = []
    for pid in ids:
        a, p = game.current().get(pid), game.players[pid]
        out.append(
            ViewResult(
                playerId=pid,
                nickname=p.nickname,
                isMain=pid == jp.mainId,
                odp=describe(q, a),
                correct=a.correct if a else None,
                points=jp.awards[pid],
            )
        )
    return out


def hostPart(game: GameState, ready: bool) -> JeopardyHost:
    judging = game.phase == "judging"
    pct = game.jeopardy.rules.get("penaltyPct", 100)
    return JeopardyHost(
        ready=ready,
        rows=results(game) if judging else [],
        minus=handPenalty(game.question["points"], pct) if judging else 0,
    )


# widok dla jednego odbiorcy; ekran (telewizor) = bez gracza i bez hosta.
# poprawne odpowiedzi: host od oceny, reszta od wyniku; przed zamknieciem nikt
def jeopardyView(
    game: GameState, playerId: str | None = None, isHost: bool = False, ready: bool = False
) -> JeopardyView:
    jp, cfg, q = game.jeopardy, game.cfg, game.question
    shown = game.phase == "reveal" or (isHost and game.phase == "judging")
    ranks = {p.id: i + 1 for i, p in enumerate(ranking(game))}
    me = None
    if playerId in game.players:
        a = game.current().get(playerId) if q else None
        mine = (
            AnswerEvent(questionKey=q["key"], optionKeys=a.optionKeys, odp=a.odp, matches=a.matches)
            if a
            else None
        )
        me = JeopardyMe(id=playerId, move=moveOf(game, playerId), answer=mine)
    timerS = jp.rules.get("timerS", cfg.timerS) if game.endsAt or game.remainingMs is not None else 0
    return JeopardyView(
        code=game.code,
        title=game.title,
        mode="jeopardy",
        phase=game.phase,
        serverNow=nowMs(),
        settings=cfg,
        categories=categories(game),
        tilesLeft=len(game.questions) - len(jp.used),
        players=[
            ViewSeat(
                id=p.id,
                nickname=p.nickname,
                score=p.score,
                rank=ranks.get(p.id, 0),
                connected=p.connected,
                isHost=p.isHost,
                move=moveOf(game, p.id),
            )
            for p in (game.players[i] for i in jp.order if i in game.players)
        ],
        turnId=jp.turnId,
        mainId=jp.mainId,
        question=questionBody(q, game.index, True) if q else None,
        category=q["category"] if q else None,
        value=q["points"] if q else 0,
        answerMode=jp.rules.get("answerMode", cfg.answerMode) if q else cfg.answerMode,
        timerEndsAt=game.endsAt,
        timerLeftMs=game.remainingMs,
        timerS=timerS,
        cancelled=jp.cancelled,
        reveal=revealBody(q, list(game.current().values())) if q and shown else None,
        results=results(game) if q and game.phase == "reveal" else [],
        me=me,
        host=hostPart(game, ready) if isHost else None,
    )
