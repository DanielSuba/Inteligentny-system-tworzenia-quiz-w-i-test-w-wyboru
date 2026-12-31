from app.game.schemas import (
    GameView,
    GradingRow,
    LeaderRow,
    ViewHost,
    ViewMe,
    ViewOption,
    ViewPlayer,
    ViewQuestion,
    ViewReveal,
)
from app.game.state import AnswerState, GameState, nowMs

REVEALED = ("reveal", "leaderboard", "finished")


def ranking(game: GameState) -> list:
    players = [p for p in game.players.values() if not p.kicked and (not p.isHost or game.cfg.hostPlays)]
    return sorted(players, key=lambda p: (-p.score, p.nickname.lower()))


# pytanie widziane przez klienta: lokalne klucze; tresc tylko gdy dany widok ma ja pokazywac
def questionView(game: GameState, withText: bool) -> ViewQuestion | None:
    q = game.question
    if not q or game.phase in ("lobby", "finished"):
        return None
    return questionBody(q, game.index, withText)


def questionBody(q: dict, index: int, withText: bool) -> ViewQuestion:
    return ViewQuestion(
        key=q["key"],
        index=index,
        type=q["type"],
        text=q["text"] if withText else None,
        media=q["media"] if withText else None,
        # dopasowanie: elementy i wiadra zawsze z tekstem (bez nich na pilocie nie da sie odpowiedziec)
        options=[
            ViewOption(key=o["key"], text=o["text"] if withText or q["type"] == "match" else None)
            for o in q["options"]
        ],
        buckets=q.get("buckets", []),
        timeLimitS=q["timeLimitS"],
    )


# ujawnienie: poprawne opcje, rozklad wyborow, wyjasnienie (tylko po zakonczeniu pytania)
def revealView(game: GameState) -> ViewReveal | None:
    q = game.question
    if not q or game.phase not in REVEALED or game.index in game.skipped:
        return None
    return revealBody(q, list(game.current().values()))


def revealBody(q: dict, answers: list[AnswerState]) -> ViewReveal:
    dist = {o["key"]: 0 for o in q["options"]}
    for a in answers:
        for k in a.optionKeys:
            dist[k] = dist.get(k, 0) + 1
    return ViewReveal(
        correctKeys=[o["key"] for o in q["options"] if o["isCorrect"]],
        accepted=q["accepted"],
        explanation=q["explanation"],
        distribution=dist,
        correctCount=sum(a.correct for a in answers),
        answers=len(answers),
        correctMatches={o["key"]: o["bucket"] for o in q["options"] if o.get("bucket") is not None},
    )


def meView(game: GameState, playerId: str) -> ViewMe | None:
    p = game.players.get(playerId)
    if not p:
        return None
    order = [x.id for x in ranking(game)]
    a = game.current().get(p.id)
    # pominiete pytanie: bez oceny (None), zeby gracz nie zobaczyl "Zle"
    shown = game.phase in REVEALED and game.index not in game.skipped
    return ViewMe(
        id=p.id,
        nickname=p.nickname,
        score=p.score,
        rank=order.index(p.id) + 1 if p.id in order else 0,
        answered=a is not None,
        lastCorrect=(a.correct if a else False) if shown and game.index >= 0 else None,
        lastPoints=a.points if shown and a else 0,
        streak=p.streak,
    )


def hostView(game: GameState) -> ViewHost:
    q = game.question
    # klucz odpowiedzi tylko dla hosta, ktory nie gra (inaczej widzi go dopiero przy ujawnieniu)
    key = None
    if q and not game.cfg.hostPlays and game.phase in ("question", "grading"):
        if q["type"] == "match":
            key = [
                f"{o['text']} → {q['buckets'][o['bucket']]}"
                for o in q["options"]
                if o.get("bucket") is not None
            ]
        else:
            key = [o["key"] for o in q["options"] if o["isCorrect"]] or q["accepted"][:1]
    grading = []
    if game.phase == "grading":
        grading = [
            GradingRow(
                playerId=a.playerId, nickname=game.players[a.playerId].nickname, odp=a.odp, correct=a.correct
            )
            for a in game.current().values()
            if a.playerId in game.players
        ]
    return ViewHost(answerKey=key, grading=grading, pausedByHostLeave=game.pausedByHostLeave)


# pelny widok dla jednego odbiorcy: gracz (playerId), host (isHost) albo oba (host, ktory gra)
def gameView(game: GameState, playerId: str | None = None, isHost: bool = False) -> GameView:
    cfg = game.cfg
    withText = isHost or cfg.display == "own_device"
    answered = game.current() if game.index >= 0 else {}
    players = [
        ViewPlayer(
            id=p.id,
            nickname=p.nickname,
            score=p.score,
            connected=p.connected,
            isHost=p.isHost,
            answered=p.id in answered,
        )
        for p in game.players.values()
        if not p.kicked
    ]
    leaders = [
        LeaderRow(
            id=p.id, nickname=p.nickname, score=p.score, delta=p.score - game.lastScores.get(p.id, p.score)
        )
        for p in ranking(game)
    ]
    return GameView(
        code=game.code,
        title=game.title,
        mode=game.mode,
        phase=game.phase,
        display=cfg.display,
        index=game.index,
        total=len(game.questions),
        question=questionView(game, withText),
        endsAt=game.endsAt if game.phase == "question" else None,
        serverNow=nowMs(),
        paused=game.paused,
        remainingMs=game.remainingMs,
        answered=len(answered),
        players=players,
        me=meView(game, playerId) if playerId else None,
        reveal=revealView(game),
        leaderboard=leaders,
        host=hostView(game) if isHost else None,
    )
