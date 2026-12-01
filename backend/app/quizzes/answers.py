import uuid

from app.quizzes.checking import checkOpen
from app.quizzes.matching import MatchResult, cleanPlaced, gradeMatch
from app.quizzes.models import Question


# ocena odpowiedzi: (poprawna/zaliczona, czesc punktow 0..1); zawsze na serwerze
def grade(
    q: Question, optionIds: list[uuid.UUID], odp: str, matches: dict | None = None
) -> tuple[bool, float]:
    if q.type == "match":
        r = gradeMatchOf(q, matches)
        return r.correct, r.fraction
    ok = isCorrect(q, optionIds, odp)
    return ok, float(ok)


# czy odpowiedz jest poprawna (gracz nie zna poprawnych odpowiedzi przed wyslaniem)
def isCorrect(q: Question, optionIds: list[uuid.UUID], odp: str, matches: dict | None = None) -> bool:
    if q.type == "match":
        return gradeMatchOf(q, matches).correct
    if q.type == "open":
        oa = q.openAnswer
        return bool(oa) and checkOpen(odp, oa.accepted, oa.fuzzyThreshold, oa.caseSensitive, oa.ignoreAccents)
    good = {o.id for o in q.options if o.isCorrect}
    return set(optionIds) == good


def gradeMatchOf(q: Question, matches: dict | None) -> MatchResult:
    items = [(str(o.id), o.bucket) for o in q.options]
    placed = cleanPlaced(matches or {}, {i for i, _ in items}, len(q.matchBuckets or []))
    return gradeMatch(items, placed, q.matchScoring or "all", q.matchMaxErrors or 0, q.matchPenalty or 25)


def correctOptionIds(q: Question) -> list[uuid.UUID]:
    return [o.id for o in q.options if o.isCorrect]


# dopasowanie: element -> wiadro (pulapki nie maja wiadra)
def correctMatches(q: Question) -> dict[uuid.UUID, int]:
    return {o.id: o.bucket for o in q.options if q.type == "match" and o.bucket is not None}


def acceptedAnswers(q: Question) -> list[str]:
    return q.openAnswer.accepted if q.openAnswer else []
