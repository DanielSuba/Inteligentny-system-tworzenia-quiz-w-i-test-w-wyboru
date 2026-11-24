import uuid

from fastapi import APIRouter, Depends, Header, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import getCurrentUser, getOptionalUser
from app.auth.models import User
from app.common.ratelimit import rateLimit
from app.common.storage import Storage, getStorage
from app.db.session import getDb
from app.linktest import attempts, export, service
from app.linktest.schemas import (
    AnalysisOut,
    AttemptState,
    StartOut,
    TestAnswerIn,
    TestIn,
    TestInfo,
    TestOut,
    TestStartIn,
    TestUpdate,
)

router = APIRouter(tags=["tests"])

# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@ Autor @@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


@router.post("/quizzes/{quizId}/tests", status_code=201)
async def createTest(
    quizId: uuid.UUID,
    data: TestIn,
    user: User = Depends(getCurrentUser),
    db: AsyncSession = Depends(getDb),
    store: Storage = Depends(getStorage),
) -> TestOut:
    return await service.testOut(db, await service.create(db, user, quizId, data, store))


@router.get("/quizzes/{quizId}/tests")
async def listTests(
    quizId: uuid.UUID, user: User = Depends(getCurrentUser), db: AsyncSession = Depends(getDb)
) -> list[TestOut]:
    return [await service.testOut(db, t) for t in await service.listForQuiz(db, user, quizId)]


@router.patch("/tests/{testId}")
async def updateTest(
    testId: uuid.UUID,
    data: TestUpdate,
    user: User = Depends(getCurrentUser),
    db: AsyncSession = Depends(getDb),
) -> TestOut:
    t = await service.ownTest(db, user, testId)
    return await service.testOut(db, await service.update(db, t, data))


@router.delete("/tests/{testId}", status_code=204)
async def deleteTest(
    testId: uuid.UUID, user: User = Depends(getCurrentUser), db: AsyncSession = Depends(getDb)
):
    t = await service.ownTest(db, user, testId)
    await db.delete(t)
    await db.commit()


# usuniecie wszystkich podejsc (dane testu) albo jednego
@router.delete("/tests/{testId}/attempts", status_code=204)
async def deleteAttempts(
    testId: uuid.UUID,
    attemptId: uuid.UUID | None = None,
    user: User = Depends(getCurrentUser),
    db: AsyncSession = Depends(getDb),
):
    await service.deleteAttempts(db, await service.ownTest(db, user, testId), attemptId)


@router.get("/tests/{testId}/analysis")
async def analysis(
    testId: uuid.UUID, user: User = Depends(getCurrentUser), db: AsyncSession = Depends(getDb)
) -> AnalysisOut:
    return await service.analyze(db, await service.ownTest(db, user, testId))


@router.get("/tests/{testId}/export.csv")
async def exportCsv(
    testId: uuid.UUID, user: User = Depends(getCurrentUser), db: AsyncSession = Depends(getDb)
):
    t = await service.ownTest(db, user, testId)
    body = await export.toCsv(db, t)
    headers = {"Content-Disposition": f'attachment; filename="test-{t.id}.csv"'}
    # BOM: Excel poprawnie czyta polskie znaki
    return Response("﻿" + body, media_type="text/csv; charset=utf-8", headers=headers)


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@ Uczestnik @@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


@router.get("/test/{token}")
async def testInfo(token: str, db: AsyncSession = Depends(getDb)) -> TestInfo:
    t = await attempts.testByToken(db, token)
    return TestInfo(title=t.title, questionCount=len(t.questions), open=t.status == "open")


# nowe podejscie (gosc albo zalogowany); limit nowych podejsc z jednego adresu
@router.post(
    "/test/{token}/attempts", status_code=201, dependencies=[Depends(rateLimit("test-start", 20, 3600))]
)
async def startAttempt(
    token: str,
    data: TestStartIn,
    user: User | None = Depends(getOptionalUser),
    db: AsyncSession = Depends(getDb),
) -> StartOut:
    t = await attempts.testByToken(db, token)
    a, raw = await attempts.start(db, t, data, user)
    s = await attempts.state(db, t, a)
    return StartOut(**s.model_dump(), attemptToken=raw)


@router.get("/test/{token}/attempt")
async def attemptState(
    token: str,
    xAttemptToken: str | None = Header(default=None, alias="X-Attempt-Token"),
    db: AsyncSession = Depends(getDb),
) -> AttemptState:
    t = await attempts.testByToken(db, token)
    return await attempts.state(db, t, await attempts.attemptByToken(db, t, xAttemptToken))


@router.post("/test/{token}/attempt/answer", dependencies=[Depends(rateLimit("test-answer", 600, 3600))])
async def answerQuestion(
    token: str,
    data: TestAnswerIn,
    xAttemptToken: str | None = Header(default=None, alias="X-Attempt-Token"),
    db: AsyncSession = Depends(getDb),
) -> AttemptState:
    t = await attempts.testByToken(db, token)
    a = await attempts.attemptByToken(db, t, xAttemptToken)
    return await attempts.answer(db, t, a, data)
