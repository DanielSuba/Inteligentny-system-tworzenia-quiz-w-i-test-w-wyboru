from collections import Counter

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.generation.models import GeneratedQuestion
from app.research.dataset import controlsOf, runsOf
from app.research.models import ControlQuestion, Experiment, JudgeEvaluation
from app.research.rating import ratingsOf
from app.research.schemas import ExperimentDetail, ExperimentOut, JudgeProgress, RunOut, SourceOut
from app.research.service import needsRetry


# liczby pytan w zadaniach: id zadania -> ile
async def counts(db: AsyncSession, jobIds: list) -> Counter:
    rows = await db.execute(
        select(GeneratedQuestion.jobId, func.count())
        .where(GeneratedQuestion.jobId.in_(jobIds))
        .group_by(GeneratedQuestion.jobId)
    )
    return Counter({k: v for k, v in rows.all()})


def summary(exp: Experiment, jobs: list, made: Counter) -> dict:
    return {
        "id": exp.id,
        "name": exp.name,
        "description": exp.description,
        "status": exp.status,
        "activity": exp.activity,
        "error": exp.error,
        "jobs": len(jobs),
        "jobsDone": sum(j.status in ("done", "error") for j in jobs),
        "jobsFailed": sum(needsRetry(j) for j in jobs),
        "questions": sum(made[j.id] for j in jobs if j.status == "done"),
        "createdAt": exp.createdAt,
    }


async def experimentOut(db: AsyncSession, exp: Experiment) -> ExperimentOut:
    jobs = [j for _, j in await runsOf(db, exp)]
    return ExperimentOut(**summary(exp, jobs, await counts(db, [j.id for j in jobs])))


async def judgeProgress(db: AsyncSession, exp: Experiment, jobIds: list) -> list[JudgeProgress]:
    questions = select(GeneratedQuestion.id).where(GeneratedQuestion.jobId.in_(jobIds))
    controls = select(ControlQuestion.id).where(ControlQuestion.experimentId == exp.id)
    tested = {(m["provider"], m["model"]) for m in exp.config["models"]}
    out = []
    for ref in exp.judges:
        mine = (JudgeEvaluation.provider == ref["provider"], JudgeEvaluation.model == ref["model"])
        count = select(func.count()).select_from(JudgeEvaluation).where(*mine)
        out.append(
            JudgeProgress(
                provider=ref["provider"],
                model=ref["model"],
                done=await db.scalar(count.where(JudgeEvaluation.questionId.in_(questions))) or 0,
                controlsDone=await db.scalar(count.where(JudgeEvaluation.controlId.in_(controls))) or 0,
                tested=(ref["provider"], ref["model"]) in tested,
            )
        )
    return out


async def detail(db: AsyncSession, exp: Experiment) -> ExperimentDetail:
    runs = await runsOf(db, exp)
    made = await counts(db, [j.id for _, j in runs])
    done = await ratingsOf(db, exp, exp.ownerId)
    return ExperimentDetail(
        **summary(exp, [j for _, j in runs], made),
        config=exp.config,
        sources=[
            SourceOut(
                key=s["key"],
                kind=s["kind"],
                name=s["name"],
                language=s["language"],
                chunks=len(s["chunkIds"]),
            )
            for s in exp.config["sources"]
        ],
        runs=[
            RunOut(
                position=r.position,
                model=j.model,
                strategy=j.strategy,
                sourceKey=r.sourceKey,
                repetition=r.repetition,
                status=j.status,
                progress=j.progress,
                questions=made[j.id],
                error=j.error,
            )
            for r, j in runs
        ],
        judges=await judgeProgress(db, exp, [j.id for _, j in runs if j.status == "done"]),
        controls=len(await controlsOf(db, exp)),
        sample=len(exp.sample),
        rated=sum(round == 1 for _, round in done),
        resample=len(exp.resample),
        rerated=sum(round == 2 for _, round in done),
    )
