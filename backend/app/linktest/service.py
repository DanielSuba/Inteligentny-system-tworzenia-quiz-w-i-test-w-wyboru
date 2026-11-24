import secrets
import uuid
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.common.storage import Storage
from app.linktest import analysis, frozen
from app.linktest.models import QuizTest, TestAnswer, TestAttempt
from app.linktest.schemas import AnalysisOut, TestIn, TestOut, TestUpdate
from app.modes.registry import factsOf, isAvailable
from app.quizzes.service import getOwned

# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@ Testy autora @@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


async def ownTest(db: AsyncSession, user: User, testId: uuid.UUID) -> QuizTest:
    t = await db.get(QuizTest, testId)
    if not t or t.ownerId != user.id:
        raise HTTPException(404, "test_not_found")
    return t


async def counts(db: AsyncSession, testId: uuid.UUID) -> tuple[int, int]:
    started = await db.scalar(select(func.count()).where(TestAttempt.testId == testId))
    finished = await db.scalar(
        select(func.count()).where(TestAttempt.testId == testId, TestAttempt.finishedAt.is_not(None))
    )
    return started or 0, finished or 0


async def testOut(db: AsyncSession, t: QuizTest) -> TestOut:
    started, finished = await counts(db, t.id)
    return TestOut(
        id=t.id,
        quizId=t.quizId,
        token=t.token,
        title=t.title,
        showAnswers=bool(t.settings.get("showAnswers")),
        status=t.status,
        questionCount=len(t.questions),
        started=started,
        finished=finished,
        createdAt=t.createdAt,
        closedAt=t.closedAt,
    )


# nowy test: zgodnosc z trybem "test" (min. 5 pytan, nie wylaczony) i kopia pytan
async def create(db: AsyncSession, user: User, quizId: uuid.UUID, data: TestIn, store: Storage) -> QuizTest:
    quiz = await getOwned(db, user, quizId)
    if not isAvailable(factsOf(quiz.questions), quiz.disabledModes or [], "test"):
        raise HTTPException(409, "mode_unavailable")
    t = QuizTest(
        quizId=quiz.id,
        ownerId=user.id,
        token=secrets.token_urlsafe(16),
        title=(data.title.strip() or quiz.title)[:120],
        settings={"showAnswers": data.showAnswers},
        questions=frozen.freeze(quiz, store),
        status="open",
    )
    db.add(t)
    await db.commit()
    await db.refresh(t)
    return t


async def listForQuiz(db: AsyncSession, user: User, quizId: uuid.UUID) -> list[QuizTest]:
    await getOwned(db, user, quizId)
    rows = await db.scalars(
        select(QuizTest).where(QuizTest.quizId == quizId).order_by(QuizTest.createdAt.desc())
    )
    return list(rows.all())


async def update(db: AsyncSession, t: QuizTest, data: TestUpdate) -> QuizTest:
    if data.status and data.status != t.status:
        t.status = data.status
        t.closedAt = datetime.now(UTC) if data.status == "closed" else None
    if data.showAnswers is not None:
        t.settings = {**t.settings, "showAnswers": data.showAnswers}
    await db.commit()
    await db.refresh(t)
    return t


# usuwa podejscia (wszystkie albo jedno); test i jego link zostaja
async def deleteAttempts(db: AsyncSession, t: QuizTest, attemptId: uuid.UUID | None = None) -> None:
    stmt = delete(TestAttempt).where(TestAttempt.testId == t.id)
    if attemptId:
        stmt = stmt.where(TestAttempt.id == attemptId)
    await db.execute(stmt)
    await db.commit()


# @@@@@@@@@@@@@@ Analiza pytan @@@@@@@@@@@@@@


# pelne podejscia i ich odpowiedzi (dane do analizy i eksportu)
async def finishedData(db: AsyncSession, t: QuizTest) -> tuple[list[TestAttempt], list[TestAnswer]]:
    attempts = list(
        (
            await db.scalars(
                select(TestAttempt).where(TestAttempt.testId == t.id).order_by(TestAttempt.startedAt)
            )
        ).all()
    )
    ids = [a.id for a in attempts]
    answers = []
    if ids:
        rows = await db.scalars(
            select(TestAnswer).where(TestAnswer.attemptId.in_(ids)).order_by(TestAnswer.createdAt)
        )
        answers = list(rows.all())
    return attempts, answers


async def analyze(db: AsyncSession, t: QuizTest) -> AnalysisOut:
    attempts, answers = await finishedData(db, t)
    done = [{"id": a.id, "score": a.score} for a in attempts if a.finishedAt]
    rows = [
        {
            "attemptId": r.attemptId,
            "questionId": str(r.questionId),
            "answer": r.answer,
            "isCorrect": r.isCorrect,
            "responseMs": r.responseMs,
        }
        for r in answers
    ]
    return AnalysisOut(
        testId=t.id,
        quizId=t.quizId,
        title=t.title,
        status=t.status,
        started=len(attempts),
        finished=len(done),
        minForD=analysis.MIN_FOR_D,
        items=analysis.itemStats(t.questions, done, rows),
    )
