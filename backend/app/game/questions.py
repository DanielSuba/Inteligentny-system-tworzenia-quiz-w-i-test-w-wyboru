import random

from app.common.storage import Storage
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
        out.append(
            {
                **q,
                "key": f"q{i}",
                "sourceId": q["id"],
                "timeLimitS": limits.get(q["id"]) or settings.timeLimitS,
                "points": points.get(q["id"]) or settings.basePoints,
                "options": [{**o, "key": f"o{j}", "sourceId": o["id"]} for j, o in enumerate(opts)],
            }
        )
    return out
