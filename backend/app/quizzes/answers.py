import uuid

from app.quizzes.checking import checkOpen
from app.quizzes.models import Question


# czy odpowiedz jest poprawna (zawsze na serwerze: gracz nie zna poprawnych odpowiedzi przed wyslaniem)
def isCorrect(q: Question, optionIds: list[uuid.UUID], odp: str) -> bool:
    if q.type == "open":
        oa = q.openAnswer
        return bool(oa) and checkOpen(odp, oa.accepted, oa.fuzzyThreshold, oa.caseSensitive, oa.ignoreAccents)
    good = {o.id for o in q.options if o.isCorrect}
    return set(optionIds) == good


def correctOptionIds(q: Question) -> list[uuid.UUID]:
    return [o.id for o in q.options if o.isCorrect]


def acceptedAnswers(q: Question) -> list[str]:
    return q.openAnswer.accepted if q.openAnswer else []
