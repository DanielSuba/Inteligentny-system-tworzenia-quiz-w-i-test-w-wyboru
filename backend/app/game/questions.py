import random

from app.common.storage import Storage
from app.game.jeopardy.schemas import Board
from app.game.schemas import GameSettings
from app.linktest.frozen import freeze
from app.quizzes.models import Quiz


# kopia pytan dla gry z lokalnymi kluczami (q0.., o0..): prawdziwe id zostaja tylko na serwerze,
# wiec gracz nie sprawdzi odpowiedzi przez POST /questions/{id}/check
def gameQuestions(
    quiz: Quiz, settings: GameSettings, store: Storage, rng: random.Random | None = None
) -> list[dict]:
    rng = rng or random.Random()
    limits = {str(q.id): q.timeLimitS for q in quiz.questions}
    points = {str(q.id): q.points for q in quiz.questions}
    items = freeze(quiz, store)
    if settings.shuffleQuestions:
        rng.shuffle(items)
    out = []
    for i, q in enumerate(items):
        opts = list(q["options"])
        if settings.shuffleOptions and q["type"] != "true_false":
            rng.shuffle(opts)
        limit = limits.get(q["id"]) or settings.timeLimitS
        out.append(localQuestion(q, i, opts, limit, points.get(q["id"]) or settings.basePoints))
    return out


def localQuestion(q: dict, i: int, opts: list[dict], timeLimitS: int, points: int) -> dict:
    return {
        **q,
        "key": f"q{i}",
        "sourceId": q["id"],
        "timeLimitS": timeLimitS,
        "points": points,
        "options": [{**o, "key": f"o{j}", "sourceId": o["id"]} for j, o in enumerate(opts)],
    }


# pytania planszy Jeopardy w kolejnosci pol (column = numer kategorii)
def boardQuestions(
    quizzes: list[Quiz], board: Board, store: Storage, rng: random.Random | None = None
) -> list[dict]:
    rng = rng or random.Random()
    byId = {q["id"]: q for quiz in quizzes for q in freeze(quiz, store)}
    out = []
    for column, c in enumerate(board.categories):
        for t in c.tiles:
            q = byId[t.questionId]
            opts = list(q["options"])
            # elementy dopasowania sa zapisane wiadrami, wiec kolejnosc zdradzalaby odpowiedz
            if q["type"] == "match":
                rng.shuffle(opts)
            local = localQuestion(q, len(out), opts, 0, t.value)
            out.append({**local, "category": c.name, "column": column})
    return out
