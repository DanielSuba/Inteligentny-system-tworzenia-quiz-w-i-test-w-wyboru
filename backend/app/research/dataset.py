import uuid
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.generation.models import GeneratedQuestion, GenerationCall, GenerationJob
from app.quizzes.models import Question
from app.research.models import ControlQuestion, Experiment, ExperimentRun, HumanRating, JudgeEvaluation
from app.sources.models import SourceChunk


# jedno pytanie eksperymentu ze wszystkim, co o nim wiadomo (jeden wiersz CSV)
@dataclass
class Row:
    g: GeneratedQuestion
    job: GenerationJob
    run: ExperimentRun
    source: dict
    judge: dict[tuple[str, str], JudgeEvaluation] = field(default_factory=dict)
    human: dict[int, HumanRating] = field(default_factory=dict)  # runda -> ocena
    quizQuestionIds: list[str] = field(default_factory=list)


# zadania eksperymentu; domyslnie bez zastapionych przez ponowienie
async def runsOf(
    db: AsyncSession, exp: Experiment, old: bool = False
) -> list[tuple[ExperimentRun, GenerationJob]]:
    q = (
        select(ExperimentRun, GenerationJob)
        .join(GenerationJob, GenerationJob.id == ExperimentRun.jobId)
        .where(ExperimentRun.experimentId == exp.id)
        .order_by(ExperimentRun.position, ExperimentRun.id)
        .execution_options(populate_existing=True)
    )
    if not old:
        q = q.where(ExperimentRun.superseded.is_(False))
    return [(r, j) for r, j in (await db.execute(q)).all()]


# pytania z zakonczonych zadan (blad i przerwanie: zadanie do ponowienia, jego pytan nie liczymy)
async def questionsOf(db: AsyncSession, exp: Experiment) -> list[Row]:
    sources = {s["key"]: s for s in exp.config["sources"]}
    runs = {j.id: (r, j) for r, j in await runsOf(db, exp) if j.status == "done"}
    found = await db.scalars(
        select(GeneratedQuestion)
        .where(GeneratedQuestion.jobId.in_(list(runs)))
        .order_by(GeneratedQuestion.idx)
        .execution_options(populate_existing=True)
    )
    rows = [Row(g, runs[g.jobId][1], runs[g.jobId][0], sources[runs[g.jobId][0].sourceKey]) for g in found]
    return sorted(rows, key=lambda x: (x.run.position, x.g.idx))


# to samo z ocenami sedziow, czlowieka i miejscami w quizach testowych
async def dataset(db: AsyncSession, exp: Experiment) -> list[Row]:
    rows = await questionsOf(db, exp)
    byId = {r.g.id: r for r in rows}
    ids = list(byId)
    for e in await db.scalars(select(JudgeEvaluation).where(JudgeEvaluation.questionId.in_(ids))):
        byId[e.questionId].judge[(e.provider, e.model)] = e
    ratings = select(HumanRating).where(HumanRating.questionId.in_(ids), HumanRating.raterId == exp.ownerId)
    for h in await db.scalars(ratings):
        byId[h.questionId].human[h.round] = h
    used = select(Question.id, Question.generatedQuestionId).where(Question.generatedQuestionId.in_(ids))
    for qid, gid in (await db.execute(used)).all():
        byId[gid].quizQuestionIds.append(str(qid))
    return rows


# wywolania modeli z calego eksperymentu, takze z zadan pozniej ponowionych
async def callsOf(
    db: AsyncSession, exp: Experiment
) -> list[tuple[ExperimentRun, GenerationJob, GenerationCall]]:
    runs = {j.id: (r, j) for r, j in await runsOf(db, exp, old=True)}
    calls = await db.scalars(
        select(GenerationCall).where(GenerationCall.jobId.in_(list(runs))).order_by(GenerationCall.idx)
    )
    out = [(*runs[c.jobId], c) for c in calls]
    return sorted(out, key=lambda x: (x[0].position, x[1].createdAt, x[2].idx))


async def controlsOf(db: AsyncSession, exp: Experiment) -> list[ControlQuestion]:
    rows = await db.scalars(
        select(ControlQuestion)
        .where(ControlQuestion.experimentId == exp.id)
        .order_by(ControlQuestion.createdAt, ControlQuestion.id)
    )
    return list(rows.all())


async def controlEvaluations(
    db: AsyncSession, exp: Experiment
) -> list[tuple[ControlQuestion, JudgeEvaluation]]:
    rows = await db.execute(
        select(ControlQuestion, JudgeEvaluation)
        .join(JudgeEvaluation, JudgeEvaluation.controlId == ControlQuestion.id)
        .where(ControlQuestion.experimentId == exp.id)
    )
    return [(c, e) for c, e in rows.all()]


# tekst zrodla do oceny: fragment materialu albo temat
async def chunkTexts(db: AsyncSession, ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
    rows = await db.execute(select(SourceChunk.id, SourceChunk.text).where(SourceChunk.id.in_(ids)))
    return {k: v for k, v in rows.all()}
