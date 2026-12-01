import secrets
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.auth.security import hashToken
from app.linktest import frozen
from app.linktest.models import QuizTest, TestAnswer, TestAttempt
from app.linktest.schemas import AttemptState, ReviewItem, TestAnswerIn, TestResult, TestStartIn


async def testByToken(db: AsyncSession, token: str) -> QuizTest:
    t = await db.scalar(select(QuizTest).where(QuizTest.token == token))
    if not t:
        raise HTTPException(404, "test_not_found")
    return t


# podejscie po tokenie z przegladarki (w bazie tylko skrot)
async def attemptByToken(db: AsyncSession, t: QuizTest, attemptToken: str | None) -> TestAttempt:
    a = None
    if attemptToken:
        a = await db.scalar(select(TestAttempt).where(TestAttempt.tokenHash == hashToken(attemptToken)))
    if not a or a.testId != t.id:
        raise HTTPException(404, "attempt_not_found")
    return a


def requireOpen(t: QuizTest) -> None:
    if t.status != "open":
        raise HTTPException(409, "test_closed")


# nowe podejscie: zgoda, nick, losowa kolejnosc pytan i opcji
async def start(
    db: AsyncSession, t: QuizTest, data: TestStartIn, user: User | None
) -> tuple[TestAttempt, str]:
    requireOpen(t)
    raw = secrets.token_urlsafe(32)
    now = datetime.now(UTC)
    a = TestAttempt(
        testId=t.id,
        userId=user.id if user else None,
        nickname=data.nickname.strip(),
        tokenHash=hashToken(raw),
        order=frozen.shuffledOrder(t.questions),
        position=0,
        consentAt=now,
        startedAt=now,
        score=0,
        maxScore=len(t.questions),
    )
    db.add(a)
    await db.commit()
    await db.refresh(a)
    return a, raw


# stan podejscia: biezace pytanie (czas liczony od jego pokazania) albo wynik
async def state(db: AsyncSession, t: QuizTest, a: TestAttempt) -> AttemptState:
    total = len(a.order["questions"])
    if a.finishedAt:
        return AttemptState(
            nickname=a.nickname, position=total, total=total, question=None, result=await result(db, t, a)
        )
    byId = {q["id"]: q for q in t.questions}
    qid = a.order["questions"][a.position]
    if not a.servedAt:
        a.servedAt = datetime.now(UTC)
        await db.commit()
    q = frozen.playerQuestion(byId[qid], a.order["options"][qid])
    return AttemptState(nickname=a.nickname, position=a.position, total=total, question=q, result=None)


# odpowiedz tylko na biezace pytanie; bez informacji zwrotnej w trakcie testu
async def answer(db: AsyncSession, t: QuizTest, a: TestAttempt, data: TestAnswerIn) -> AttemptState:
    requireOpen(t)
    if a.finishedAt:
        raise HTTPException(409, "attempt_finished")
    qid = a.order["questions"][a.position]
    if str(data.questionId) != qid:
        raise HTTPException(409, "not_current_question")
    q = {x["id"]: x for x in t.questions}[qid]
    ok, fraction = frozen.grade(q, data.optionIds, data.odp, data.matches)
    now = datetime.now(UTC)
    served = a.servedAt or now
    if q["type"] == "open":
        stored = {"odp": data.odp}
    elif q["type"] == "match":
        # zaliczone 0/1 liczy sie do wyniku i p/D; dokladna czesc punktow zostaje w odpowiedzi (CSV)
        stored = {"matches": {str(k): v for k, v in data.matches.items()}, "fraction": fraction}
    else:
        stored = {"optionIds": [str(i) for i in data.optionIds]}
    db.add(
        TestAnswer(
            attemptId=a.id,
            questionId=data.questionId,
            position=a.position,
            answer=stored,
            isCorrect=ok,
            responseMs=max(0, int((now - served).total_seconds() * 1000)),
        )
    )
    a.score += int(ok)
    a.position += 1
    a.servedAt = None
    if a.position >= len(a.order["questions"]):
        a.finishedAt = now
    await db.commit()
    return await state(db, t, a)


# wynik po zakonczeniu; poprawne odpowiedzi tylko gdy autor je wlaczyl
async def result(db: AsyncSession, t: QuizTest, a: TestAttempt) -> TestResult:
    pct = round(100 * a.score / a.maxScore) if a.maxScore else 0
    review = None
    if t.settings.get("showAnswers"):
        rows = await db.scalars(
            select(TestAnswer).where(TestAnswer.attemptId == a.id).order_by(TestAnswer.position)
        )
        byId = {q["id"]: q for q in t.questions}
        review = []
        for r in rows.all():
            q = byId[str(r.questionId)]
            review.append(
                ReviewItem(
                    text=q["text"],
                    correct=r.isCorrect,
                    correctAnswers=frozen.correctTexts(q),
                    yourAnswer=frozen.answerTexts(q, r.answer),
                )
            )
    return TestResult(score=a.score, maxScore=a.maxScore, pct=pct, review=review)
