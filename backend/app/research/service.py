import uuid
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.generation import estimate as est
from app.generation.chunks import pickChunks, sizesOf
from app.generation.create import newJob
from app.generation.keys import keySourceOf
from app.generation.models import GenerationJob
from app.generation.schemas import JobIn
from app.generation.stale import INTERRUPTED
from app.research.dataset import runsOf
from app.research.models import Experiment, ExperimentRun
from app.research.schemas import ExperimentEstimate, ExperimentIn
from app.sources.service import chunksOf, getOwnDocument


# eksperyment wlasciciela albo 404
async def getOwn(db: AsyncSession, user: User, expId: uuid.UUID) -> Experiment:
    exp = await db.get(Experiment, expId, populate_existing=True)
    if not exp or exp.ownerId != user.id:
        raise HTTPException(404, "experiment_not_found")
    return exp


# zrodla z ustalonymi fragmentami: kazda konfiguracja dostanie dokladnie te same
async def fixSources(db: AsyncSession, user: User, data: ExperimentIn) -> list[dict]:
    out = []
    for i, s in enumerate(data.sources, start=1):
        item = {"key": f"s{i}", "kind": s.kind, "language": s.language, "chunkIds": []}
        if s.kind == "material":
            doc = await getOwnDocument(db, user, s.documentId)
            n = len(sizesOf("material", data.count))
            picked = await pickChunks(await chunksOf(db, [doc.id]), "", n)
            ids = list(dict.fromkeys(str(c.id) for c in picked))
            item |= {
                "documentId": str(doc.id),
                "name": doc.name,
                "chunkIds": ids,
                "tokens": max(c.tokenCount for c in picked),
            }
        else:
            item |= {"name": s.topic.strip(), "topic": s.topic.strip()}
        out.append(item)
    return out


# $$$$$$$$$$$$$ Szacunek $$$$$$$$$$$$$$$$$


async def estimate(db: AsyncSession, user: User, data: ExperimentIn) -> ExperimentEstimate:
    sources = await fixSources(db, user, data)
    jobs = len(sources) * len(data.models) * len(data.strategies) * data.repetitions
    calls, total, cost, unknown = 0, est.Tokens(), 0.0, set()
    for m in data.models:
        main = (m.provider, m.model)
        critic = (data.critic.provider, data.critic.model) if data.critic else main
        for strategy in data.strategies:
            for s in sources:
                sizes = sizesOf(s["kind"], data.count)
                t = est.Tokens()
                for size in sizes:
                    t += est.portion(strategy, size, s.get("tokens", 20), data.rounds)
                calls += est.callsFor(strategy, len(sizes), data.rounds)
                total += t
                c = est.costOfTokens(t, main, critic)
                cost += c or 0
            used = [main, critic] if strategy == "critic" else [main]
            unknown |= {model for provider, model in used if est.priceOf(provider, model) is None}
    reps = data.repetitions
    return ExperimentEstimate(
        jobs=jobs,
        questions=jobs * data.count,
        calls=calls * reps,
        tokensIn=(total.tin + total.criticIn) * reps,
        tokensOut=(total.tout + total.criticOut) * reps,
        costUsd=None if unknown else round(cost * reps, 4),
        unknownPrices=sorted(unknown),
    )


# %%%%%%%%%%%%%% Tworzenie %%%%%%%%%%%%%%


# zapisuje eksperyment i wszystkie zadania (bez startu). Zadania ida modelami,
# zeby LM Studio nie przeladowywalo modelu przy kazdym zadaniu
async def create(db: AsyncSession, user: User, data: ExperimentIn) -> Experiment:
    sources = await fixSources(db, user, data)
    keys = {(m.provider, m.model): await keySourceOf(db, user.id, m.provider, m.model) for m in data.models}
    criticKey = None
    if "critic" in data.strategies and data.critic:
        criticKey = await keySourceOf(db, user.id, data.critic.provider, data.critic.model)
    config = data.model_dump(mode="json", exclude={"name", "description"})
    exp = Experiment(
        id=uuid.uuid4(),
        ownerId=user.id,
        name=data.name.strip(),
        description=data.description.strip(),
        config={**config, "sources": sources},
        status="ready",
        activity="generate",
        judges=[],
        sample=[],
        resample=[],
    )
    db.add(exp)
    await db.flush()
    position = 0
    for m in data.models:
        for strategy in data.strategies:
            # krytyk na kluczu systemowym: zadanie tez liczy sie do limitu dziennego
            shared = strategy == "critic" and criticKey == "system"
            keySource = "system" if shared else keys[(m.provider, m.model)]
            for rep in range(1, data.repetitions + 1):
                for s in sources:
                    job = newJob(
                        user.id,
                        jobData(data, m, strategy, s),
                        keySource,
                        quizId=None,
                        extra={"chunkIds": s["chunkIds"]},
                    )
                    db.add(job)
                    await db.flush()
                    db.add(
                        ExperimentRun(
                            experimentId=exp.id,
                            jobId=job.id,
                            position=position,
                            sourceKey=s["key"],
                            repetition=rep,
                        )
                    )
                    position += 1
    await db.commit()
    return exp


def jobData(data: ExperimentIn, m, strategy: str, s: dict) -> JobIn:
    return JobIn(
        quizId=uuid.UUID(int=0),  # nieuzywane: zadanie eksperymentu nie ma quizu
        provider=m.provider,
        model=m.model,
        strategy=strategy,
        critic=data.critic,
        rounds=data.rounds,
        mode=s["kind"],
        documentIds=[s["documentId"]] if s["kind"] == "material" else [],
        topic=s.get("topic", ""),
        count=data.count,
        types=data.types,
        difficulty=data.difficulty,
        language=s["language"],
        temperature=data.temperature,
    )


# &&&&&&&&&&&&&&& Sterowanie &&&&&&&&&&&&&&&


# do ponowienia: czesc pytan przepadla przez dostawce albo zadanie zostalo przerwane.
# Zla odpowiedz modelu to wynik badania, wiec jej nie powtarzamy
def needsRetry(job: GenerationJob) -> bool:
    return job.status in ("done", "error") and (job.apiFailures > 0 or job.error == INTERRUPTED)


# nowe zadania w miejsce nieudanych; stare zostaja w bazie i w eksporcie wywolan
async def retryFailed(db: AsyncSession, exp: Experiment) -> int:
    if exp.sample:
        raise HTTPException(409, "sample_exists")  # ponowienie podmieniloby pytania juz wylosowane do oceny
    n = 0
    for run, job in await runsOf(db, exp):
        if not needsRetry(job):
            continue
        fresh = GenerationJob(
            id=uuid.uuid4(),
            **{
                f: getattr(job, f)
                for f in (
                    "userId",
                    "quizId",
                    "sourceMode",
                    "strategy",
                    "provider",
                    "model",
                    "keySource",
                    "promptVersion",
                    "promptHash",
                    "params",
                    "documentIds",
                )
            },
        )
        db.add(fresh)
        await db.flush()
        run.superseded = True
        db.add(
            ExperimentRun(
                experimentId=exp.id,
                jobId=fresh.id,
                position=run.position,
                sourceKey=run.sourceKey,
                repetition=run.repetition,
            )
        )
        n += 1
    return n


# ustawia eksperyment jako dzialajacy; petle uruchamia zadanie w kolejce
async def begin(db: AsyncSession, exp: Experiment, activity: str) -> uuid.UUID:
    if exp.status == "running":
        raise HTTPException(409, "experiment_running")
    exp.status, exp.activity, exp.error = "running", activity, None
    exp.runToken, exp.heartbeatAt, exp.finishedAt = uuid.uuid4(), datetime.now(UTC), None
    await db.commit()
    return exp.runToken


async def remove(db: AsyncSession, exp: Experiment) -> None:
    jobs = select(ExperimentRun.jobId).where(ExperimentRun.experimentId == exp.id)
    ids = list((await db.scalars(jobs)).all())
    await db.delete(exp)
    await db.flush()
    await db.execute(delete(GenerationJob).where(GenerationJob.id.in_(ids)))
    await db.commit()
