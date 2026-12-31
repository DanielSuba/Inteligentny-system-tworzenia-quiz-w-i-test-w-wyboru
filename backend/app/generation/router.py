import uuid

from fastapi import APIRouter, Depends, HTTPException
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import getCurrentUser
from app.auth.models import User
from app.common.ratelimit import rateLimit
from app.common.safety import redact
from app.common.storage import Storage, getStorage
from app.db.redis import getRedis
from app.db.session import getDb
from app.generation import estimate as est
from app.generation import limits, review, runner
from app.generation.chunks import sizesOf
from app.generation.create import newJob
from app.generation.keys import keySourceOf
from app.generation.models import GeneratedQuestion, GenerationJob
from app.generation.schemas import AcceptAllIn, EstimateOut, GenQuestionOut, JobIn, JobOut
from app.generation.stale import expireStale
from app.generation.tasks import generateTask
from app.quizzes.convert import questionOut
from app.quizzes.schemas import QuestionIn, QuestionOut
from app.quizzes.service import getOwned
from app.sources.models import SourceChunk
from app.sources.service import getOwnDocument

router = APIRouter(tags=["generation"])

CHUNK_TOKENS = 800


# szacunek tokenow i kosztu przed uruchomieniem (ceny z models.yaml albo cennika LiteLLM)
async def estimate(db: AsyncSession, user: User, data: JobIn) -> EstimateOut:
    source = 0
    if data.mode == "material":
        docs = [await getOwnDocument(db, user, d) for d in data.documentIds]
        source = min(CHUNK_TOKENS, max(d.tokenCount for d in docs))
    total = est.Tokens()
    for size in sizesOf(data.mode, data.count):
        total += est.portion(data.strategy, size, source, data.rounds)
    main = (data.provider, data.model)
    critic = (data.critic.provider, data.critic.model) if data.critic else main
    cost = est.costOfTokens(total, main, critic)
    return EstimateOut(
        tokensIn=total.tin + total.criticIn,
        tokensOut=total.tout + total.criticOut,
        costUsd=round(cost, 4) if cost is not None else None,
    )


async def jobOut(db: AsyncSession, job: GenerationJob, withQuestions: bool) -> JobOut:
    out = JobOut.model_validate(job, from_attributes=True)
    if withQuestions:
        rows = await db.scalars(
            select(GeneratedQuestion).where(GeneratedQuestion.jobId == job.id).order_by(GeneratedQuestion.idx)
        )
        qs = []
        for g in rows.all():
            chunk = await db.get(SourceChunk, g.chunkId) if g.chunkId else None
            qs.append(
                GenQuestionOut.model_validate({**g.__dict__, "chunkText": chunk.text if chunk else None})
            )
        out.questions = qs
    return out


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@ Zadania generowania @@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


@router.post("/generation/estimate")
async def estimateCost(
    data: JobIn, user: User = Depends(getCurrentUser), db: AsyncSession = Depends(getDb)
) -> EstimateOut:
    await getOwned(db, user, data.quizId)
    return await estimate(db, user, data)


# start generowania: sprawdza dostep do quizu, materialow i klucza, potem wrzuca zadanie do kolejki
@router.post("/generation/jobs", status_code=201)
async def startJob(
    data: JobIn,
    user: User = Depends(getCurrentUser),
    db: AsyncSession = Depends(getDb),
    redis: Redis = Depends(getRedis),
) -> JobOut:
    await getOwned(db, user, data.quizId)
    for docId in data.documentIds:
        await getOwnDocument(db, user, docId)
    sources = [await keySourceOf(db, user.id, data.provider, data.model)]
    if data.strategy == "critic" and data.critic:
        sources.append(await keySourceOf(db, user.id, data.critic.provider, data.critic.model))
    # klucz systemowy: dzienny limit wywolan modelu
    keySource = "system" if "system" in sources else sources[0]
    if keySource == "system":
        await limits.useDaily(redis, user.id, limits.plannedCalls(data))

    job = newJob(user.id, data, keySource, quizId=data.quizId)
    db.add(job)
    await db.commit()
    await generateTask.kiq(str(job.id))
    await db.refresh(job)
    return await jobOut(db, job, False)


@router.get("/generation/jobs")
async def listJobs(
    quizId: uuid.UUID, user: User = Depends(getCurrentUser), db: AsyncSession = Depends(getDb)
) -> list[JobOut]:
    await getOwned(db, user, quizId)
    await expireStale(db)
    rows = await db.scalars(
        select(GenerationJob)
        .where(GenerationJob.quizId == quizId)
        .order_by(GenerationJob.createdAt.desc())
        .limit(20)
    )
    return [await jobOut(db, j, False) for j in rows.all()]


@router.get("/generation/jobs/{jobId}")
async def getJob(
    jobId: uuid.UUID, user: User = Depends(getCurrentUser), db: AsyncSession = Depends(getDb)
) -> JobOut:
    await expireStale(db)
    job = await db.get(GenerationJob, jobId, populate_existing=True)
    if not job or job.userId != user.id:
        raise HTTPException(404, "job_not_found")
    return await jobOut(db, job, True)


# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$
# $$$$$$$$$$$$$$$ Recenzja $$$$$$$$$$$$$$$$
# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$


@router.post("/generated/{gid}/accept")
async def acceptQuestion(
    gid: uuid.UUID,
    edited: QuestionIn | None = None,
    user: User = Depends(getCurrentUser),
    db: AsyncSession = Depends(getDb),
    store: Storage = Depends(getStorage),
) -> QuestionOut:
    return questionOut(await review.accept(db, user, gid, edited), store)


@router.post("/generated/{gid}/reject", status_code=204)
async def rejectQuestion(
    gid: uuid.UUID, user: User = Depends(getCurrentUser), db: AsyncSession = Depends(getDb)
) -> None:
    await review.reject(db, user, gid)


# przyjmuje wszystkie poprawne pytania, ktore czekaja na recenzje (reszta zostaje do recznej decyzji)
# czy link do mediow dziala: wedlug serwera, a gdy serwis go nie wpuscil, wedlug przegladarki
def mediaOk(g: GeneratedQuestion, images: dict[uuid.UUID, bool]) -> bool:
    m = g.parsed.get("media") or {}
    return not m.get("error") and images.get(g.id, not m.get("unverified"))


@router.post("/generation/jobs/{jobId}/accept-all")
async def acceptAll(
    jobId: uuid.UUID,
    data: AcceptAllIn | None = None,
    user: User = Depends(getCurrentUser),
    db: AsyncSession = Depends(getDb),
) -> dict:
    job = await db.get(GenerationJob, jobId)
    if not job or job.userId != user.id:
        raise HTTPException(404, "job_not_found")
    review.checkReviewable(job)
    pending = (
        await db.scalars(
            select(GeneratedQuestion).where(
                GeneratedQuestion.jobId == jobId, GeneratedQuestion.status == "pending"
            )
        )
    ).all()
    # hurtem tylko pytania bez zastrzezen: bez bledow, z cytatem w materiale (gdy byl material),
    # bez duplikatu, z dzialajacym linkiem do mediow (gdy byl)
    ids = [
        g.id
        for g in pending
        if not g.validationErrors
        and g.grounded is not False
        and not g.duplicateOf
        and mediaOk(g, data.images if data else {})
    ]
    for gid in ids:
        await review.accept(db, user, gid, None)
    return {"accepted": len(ids), "skipped": len(pending) - len(ids)}


# nowa wersja jednego pytania (to samo zadanie, ten sam fragment materialu)
@router.post("/generated/{gid}/regenerate", dependencies=[Depends(rateLimit("regenerate", 60, 3600))])
async def regenerate(
    gid: uuid.UUID,
    user: User = Depends(getCurrentUser),
    db: AsyncSession = Depends(getDb),
    redis: Redis = Depends(getRedis),
) -> GenQuestionOut:
    g, job = await review.getOwnGenerated(db, user, gid)
    if g.status != "pending":
        raise HTTPException(409, "already_reviewed")
    review.checkReviewable(job)
    if job.provider == "external":
        raise HTTPException(409, "external_job")  # pytania z czatu: aplikacja nie zna modelu
    # na kluczu systemowym wywolania licza sie do limitu dziennego
    if job.keySource == "system":
        calls = est.callsFor(job.strategy, 1, job.params.get("rounds", 1))
        await limits.useDaily(redis, user.id, calls)
    try:
        new = await runner.regenerateOne(db, job, g)
    except RuntimeError as e:
        raise HTTPException(400, str(e)) from e
    except Exception as e:
        raise HTTPException(502, "model_error") from Exception(redact(str(e)))
    chunk = await db.get(SourceChunk, new.chunkId) if new.chunkId else None
    return GenQuestionOut.model_validate({**new.__dict__, "chunkText": chunk.text if chunk else None})
