import uuid
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select

from app.db.redis import redis
from app.db.session import makeSession
from app.generation.chunks import sizesOf
from app.generation.estimate import callsFor
from app.generation.limits import useDaily
from app.generation.models import GeneratedQuestion, GenerationJob
from app.generation.runner import runJob
from app.research.judge import judgeNext
from app.research.models import Experiment, ExperimentRun

MAX_FAILS = 3  # tyle nieudanych krokow z rzedu wstrzymuje eksperyment (np. wylaczone LM Studio)


# eksperyment, jesli ta petla ma nadal prawo dzialac (nie wstrzymany i nie wznowiony przez inna)
async def alive(db, expId: uuid.UUID, token: uuid.UUID) -> Experiment | None:
    exp = await db.get(Experiment, expId, populate_existing=True)
    if not exp or exp.status != "running" or exp.runToken != token:
        return None
    exp.heartbeatAt = datetime.now(UTC)
    await db.commit()
    return exp


async def stop(db, exp: Experiment, status: str, error: str | None = None) -> None:
    exp.status, exp.error = status, error
    exp.finishedAt = datetime.now(UTC) if status == "done" else None
    await db.commit()


# petla eksperymentu: kolejne zadania generowania albo kolejne oceny sedziego
async def runExperiment(expId: uuid.UUID, token: uuid.UUID) -> None:
    fails = 0
    skipped: set = set()  # oceny, ktore w tym przebiegu sie nie udaly
    while True:
        async with makeSession() as db:
            exp = await alive(db, expId, token)
            if not exp:
                return
            if fails >= MAX_FAILS:
                return await stop(db, exp, "paused", "provider_errors")
            try:
                if exp.activity == "judge":
                    ok = await judgeNext(db, redis, exp, skipped)
                else:
                    ok = await generateNext(db, exp)
            except HTTPException as e:  # dzienny limit klucza systemowego
                return await stop(db, exp, "paused", str(e.detail))
            except Exception:
                return await stop(db, exp, "paused", "server_error")
            if ok is None:
                exp = await alive(db, expId, token)
                if exp:
                    await stop(db, exp, "done", "judge_partial" if skipped else None)
                return
        fails = 0 if ok else fails + 1


# nastepne zadanie z kolejki eksperymentu; None = nie ma wiecej, False = nic nie wygenerowalo
async def generateNext(db, exp: Experiment) -> bool | None:
    job = await db.scalar(
        select(GenerationJob)
        .join(ExperimentRun, ExperimentRun.jobId == GenerationJob.id)
        .where(ExperimentRun.experimentId == exp.id, GenerationJob.status == "queued")
        .order_by(ExperimentRun.position)
        .limit(1)
    )
    if not job:
        return None
    if job.keySource == "system":
        portions = len(sizesOf(job.sourceMode, job.params["count"]))
        await useDaily(redis, job.userId, callsFor(job.strategy, portions, job.params.get("rounds", 1)))
    await runJob(job.id)
    await db.refresh(job)
    made = await db.scalar(select(GeneratedQuestion.id).where(GeneratedQuestion.jobId == job.id).limit(1))
    return made is not None or job.apiFailures == 0
