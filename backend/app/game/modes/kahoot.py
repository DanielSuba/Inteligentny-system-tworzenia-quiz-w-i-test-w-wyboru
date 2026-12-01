import uuid

from app.game.modes.base import GameMode
from app.game.schemas import AnswerEvent
from app.game.state import AnswerState, GameState, PlayerState
from app.linktest.frozen import grade

# bonus za serie: +10% punktow bazowych za kazda kolejna dobra odpowiedz, maks. 5
STREAK_STEP = 0.1
STREAK_MAX = 5


# punkty za dobra odpowiedz: z bonusem za szybkosc od 50% (na koniec czasu) do 100% (od razu)
def points(base: int, ms: int, limitMs: int, speedBonus: bool) -> int:
    if not speedBonus:
        return base
    part = min(1.0, max(0.0, ms / limitMs)) if limitMs else 0.0
    return round(base * (1 - part / 2))


def streakBonus(base: int, streak: int) -> int:
    return round(base * STREAK_STEP * min(max(streak - 1, 0), STREAK_MAX))


# Kahoot: pytanie na czas, wszyscy odpowiadaja naraz, punkty za poprawnosc i szybkosc
class KahootMode(GameMode):
    id = "kahoot"

    def needsGrading(self, game: GameState) -> bool:
        q = game.question
        return bool(q) and q["type"] == "open" and game.cfg.openGrading == "host" and bool(game.current())

    def handleAnswer(self, game: GameState, player: PlayerState, ev: AnswerEvent, ms: int) -> AnswerState:
        q = game.question
        byKey = {o["key"]: o["sourceId"] for o in q["options"]}
        keys = [k for k in dict.fromkeys(ev.optionKeys) if k in byKey]
        ids = [uuid.UUID(byKey[k]) for k in keys]
        matches = {k: v for k, v in ev.matches.items() if k in byKey} if q["type"] == "match" else {}
        ok, fraction = grade(q, ids, ev.odp, {byKey[k]: v for k, v in matches.items()})
        return AnswerState(
            playerId=player.id,
            optionKeys=keys if q["type"] != "match" else [],
            odp=ev.odp.strip(),
            matches=matches,
            correct=ok,
            fraction=fraction,
            ms=ms,
        )

    def score(self, game: GameState) -> None:
        q, cfg = game.question, game.cfg
        limitMs = q["timeLimitS"] * 1000
        game.lastScores = {p.id: p.score for p in game.players.values()}
        answers = game.current()
        for p in game.answering():
            a = answers.get(p.id)
            # dopasowanie moze dac czesc punktow; reszta typow: 0 albo 1 (takze po ocenie hosta)
            frac = (a.fraction if q["type"] == "match" else float(a.correct)) if a else 0.0
            if a:
                a.points = round(points(q["points"], a.ms, limitMs, cfg.speedBonus) * frac)
            # seria tylko za zaliczone pytanie
            if a and a.correct:
                p.streak += 1
                if cfg.streakBonus:
                    a.points += streakBonus(q["points"], p.streak)
            else:
                p.streak = 0
            if a:
                p.score += a.points
