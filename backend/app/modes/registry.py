import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modes import jeopardy, kahoot, learn, test
from app.modes.base import Mode, QuizFacts
from app.modes.schemas import IssueOut, ModeStatus
from app.quizzes.models import Question

# wszystkie tryby gry; nowy tryb = nowy plik w app/modes/ i wpis tutaj
MODES: list[Mode] = [learn.MODE, test.MODE, kahoot.MODE, jeopardy.MODE]
BY_ID = {m.id: m for m in MODES}


# fakty z wczytanych pytan (jeden quiz)
def factsOf(questions) -> QuizFacts:
    f = QuizFacts(count=len(questions))
    for q in questions:
        f.types[q.type] += 1
        if q.category and q.category.strip():
            f.categories[q.category.strip().lower()] += 1
    return f


# fakty dla wielu quizow jednym zapytaniem (listy bez wczytywania pytan)
async def factsFor(db: AsyncSession, quizIds: list[uuid.UUID]) -> dict[uuid.UUID, QuizFacts]:
    out = {i: QuizFacts() for i in quizIds}
    if not quizIds:
        return out
    cat = func.lower(func.trim(Question.category))
    rows = await db.execute(
        select(Question.quizId, Question.type, cat, func.count())
        .where(Question.quizId.in_(quizIds))
        .group_by(Question.quizId, Question.type, cat)
    )
    for quizId, qtype, category, n in rows.all():
        f = out[quizId]
        f.count += n
        f.types[qtype] += n
        if category:
            f.categories[category] += n
    return out


# zgodnosc quizu z kazdym trybem: mozliwy (regula), wylaczony przez autora, dostepny
def statusOf(f: QuizFacts, disabled: list[str]) -> list[ModeStatus]:
    out = []
    for m in MODES:
        issues = m.check(f)
        out.append(
            ModeStatus(
                id=m.id,
                ready=m.ready,
                possible=not issues,
                disabled=m.id in disabled,
                available=not issues and m.id not in disabled,
                issues=[IssueOut(code=i.code, need=i.need, have=i.have) for i in issues],
            )
        )
    return out


def isAvailable(f: QuizFacts, disabled: list[str], modeId: str) -> bool:
    m = BY_ID.get(modeId)
    return bool(m) and modeId not in disabled and not m.check(f)
