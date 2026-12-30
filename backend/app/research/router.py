import uuid

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import getCurrentUser
from app.auth.models import User
from app.common.ratelimit import rateLimit
from app.db.session import getDb
from app.generation.keys import keySourceOf
from app.generation.tasks import experimentTask
from app.research import controls, export, quizmake, rating, service, view
from app.research.dataset import controlsOf, questionsOf
from app.research.models import ControlQuestion, Experiment
from app.research.results import results
from app.research.schemas import (
    AutoControlsIn,
    ControlIn,
    ControlOut,
    ExperimentDetail,
    ExperimentEstimate,
    ExperimentIn,
    ExperimentOut,
    JudgeStartIn,
    QuizFromIn,
    QuizFromOut,
    RatingIn,
    RatingState,
    ResultsOut,
    SampleIn,
)
from app.research.stale import pauseStale

router = APIRouter(prefix="/experiments", tags=["research"])


# eksperyment zalogowanego uzytkownika (cudzy = 404)
async def ownExperiment(
    expId: uuid.UUID, user: User = Depends(getCurrentUser), db: AsyncSession = Depends(getDb)
) -> Experiment:
    await pauseStale(db)
    return await service.getOwn(db, user, expId)


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@ Eksperymenty @@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


@router.get("")
async def listExperiments(
    user: User = Depends(getCurrentUser), db: AsyncSession = Depends(getDb)
) -> list[ExperimentOut]:
    await pauseStale(db)
    rows = await db.scalars(
        select(Experiment).where(Experiment.ownerId == user.id).order_by(Experiment.createdAt.desc())
    )
    return [await view.experimentOut(db, e) for e in rows.all()]


@router.post("/estimate")
async def estimate(
    data: ExperimentIn, user: User = Depends(getCurrentUser), db: AsyncSession = Depends(getDb)
) -> ExperimentEstimate:
    return await service.estimate(db, user, data)


@router.post("", status_code=201, dependencies=[Depends(rateLimit("experiment", 30, 3600))])
async def create(
    data: ExperimentIn, user: User = Depends(getCurrentUser), db: AsyncSession = Depends(getDb)
) -> ExperimentDetail:
    return await view.detail(db, await service.create(db, user, data))


@router.get("/{expId}")
async def get(
    exp: Experiment = Depends(ownExperiment), db: AsyncSession = Depends(getDb)
) -> ExperimentDetail:
    return await view.detail(db, exp)


@router.delete("/{expId}", status_code=204)
async def delete(exp: Experiment = Depends(ownExperiment), db: AsyncSession = Depends(getDb)) -> None:
    if exp.status == "running":
        raise HTTPException(409, "experiment_running")
    await service.remove(db, exp)


# $$$$$$$$$$$$$ Sterowanie $$$$$$$$$$$$$$$


async def launch(db: AsyncSession, exp: Experiment, activity: str) -> ExperimentDetail:
    token = await service.begin(db, exp, activity)
    await experimentTask.kiq(str(exp.id), str(token))
    await db.refresh(exp)
    return await view.detail(db, exp)


# start albo wznowienie generowania: wykonuje zadania, ktore jeszcze czekaja
@router.post("/{expId}/start")
async def start(
    exp: Experiment = Depends(ownExperiment), db: AsyncSession = Depends(getDb)
) -> ExperimentDetail:
    return await launch(db, exp, "generate")


# pauza: trwajace zadanie jeszcze sie dokonczy, nastepne juz nie ruszy
@router.post("/{expId}/pause")
async def pause(
    exp: Experiment = Depends(ownExperiment), db: AsyncSession = Depends(getDb)
) -> ExperimentDetail:
    if exp.status != "running":
        raise HTTPException(409, "experiment_not_running")
    exp.status, exp.error = "paused", None
    await db.commit()
    return await view.detail(db, exp)


@router.post("/{expId}/retry")
async def retry(
    exp: Experiment = Depends(ownExperiment), db: AsyncSession = Depends(getDb)
) -> ExperimentDetail:
    if exp.status == "running":
        raise HTTPException(409, "experiment_running")
    await service.retryFailed(db, exp)
    return await launch(db, exp, "generate")


# sedzia AI: ocenia wszystkie pytania i zestaw kontrolny (tylko brakujace oceny)
@router.post("/{expId}/judge")
async def judge(
    data: JudgeStartIn, exp: Experiment = Depends(ownExperiment), db: AsyncSession = Depends(getDb)
) -> ExperimentDetail:
    if exp.status == "running":
        raise HTTPException(409, "experiment_running")
    if not await questionsOf(db, exp):
        raise HTTPException(409, "no_questions")
    for j in data.judges:
        await keySourceOf(db, exp.ownerId, j.provider, j.model)
    exp.judges = [dict(t) for t in dict.fromkeys(tuple(j.model_dump().items()) for j in data.judges)]
    return await launch(db, exp, "judge")


# %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
# %%%%%%%%%%%% Pytania kontrolne %%%%%%%%%%%
# %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%


@router.get("/{expId}/controls")
async def listControls(
    exp: Experiment = Depends(ownExperiment), db: AsyncSession = Depends(getDb)
) -> list[ControlOut]:
    return [ControlOut.model_validate(c, from_attributes=True) for c in await controlsOf(db, exp)]


@router.post("/{expId}/controls/auto", status_code=201)
async def autoControls(
    data: AutoControlsIn, exp: Experiment = Depends(ownExperiment), db: AsyncSession = Depends(getDb)
) -> list[ControlOut]:
    made = await controls.addAuto(db, exp, data)
    return [ControlOut.model_validate(c, from_attributes=True) for c in made]


@router.post("/{expId}/controls", status_code=201)
async def addControl(
    data: ControlIn, exp: Experiment = Depends(ownExperiment), db: AsyncSession = Depends(getDb)
) -> ControlOut:
    return ControlOut.model_validate(await controls.addManual(db, exp, data), from_attributes=True)


@router.delete("/{expId}/controls/{controlId}", status_code=204)
async def deleteControl(
    controlId: uuid.UUID, exp: Experiment = Depends(ownExperiment), db: AsyncSession = Depends(getDb)
) -> None:
    c = await db.get(ControlQuestion, controlId)
    if not c or c.experimentId != exp.id:
        raise HTTPException(404, "question_not_found")
    await db.delete(c)
    await db.commit()


# &&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&
# &&&&&&&&&&&&&& Slepa ocena &&&&&&&&&&&&&&
# &&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&


@router.post("/{expId}/sample")
async def drawSample(
    data: SampleIn, exp: Experiment = Depends(ownExperiment), db: AsyncSession = Depends(getDb)
) -> ExperimentDetail:
    if exp.status == "running" and exp.activity == "generate":
        raise HTTPException(409, "experiment_running")
    await rating.draw(db, exp, data)
    return await view.detail(db, exp)


@router.get("/{expId}/rating")
async def ratingState(
    exp: Experiment = Depends(ownExperiment),
    user: User = Depends(getCurrentUser),
    db: AsyncSession = Depends(getDb),
) -> RatingState:
    return await rating.state(db, exp, user)


@router.post("/{expId}/rating")
async def rate(
    data: RatingIn,
    exp: Experiment = Depends(ownExperiment),
    user: User = Depends(getCurrentUser),
    db: AsyncSession = Depends(getDb),
) -> RatingState:
    return await rating.save(db, exp, user, data)


# ||||||||||||||||||||||||||||||||||||||||
# |||||||||||| Wyniki i eksport ||||||||||
# ||||||||||||||||||||||||||||||||||||||||


@router.get("/{expId}/results")
async def getResults(
    exp: Experiment = Depends(ownExperiment), db: AsyncSession = Depends(getDb)
) -> ResultsOut:
    return await results(db, exp)


@router.get("/{expId}/export/{kind}.csv")
async def exportCsv(
    kind: str, exp: Experiment = Depends(ownExperiment), db: AsyncSession = Depends(getDb)
) -> Response:
    makers = {"questions": export.questionsCsv, "calls": export.callsCsv, "controls": export.controlsCsv}
    if kind not in makers:
        raise HTTPException(404, "not_found")
    body = await makers[kind](db, exp)
    headers = {"Content-Disposition": f'attachment; filename="{kind}-{exp.id}.csv"'}
    # BOM: Excel poprawnie czyta polskie znaki
    return Response("\ufeff" + body, media_type="text/csv; charset=utf-8", headers=headers)


@router.post("/{expId}/quiz", status_code=201)
async def quizFrom(
    data: QuizFromIn,
    exp: Experiment = Depends(ownExperiment),
    user: User = Depends(getCurrentUser),
    db: AsyncSession = Depends(getDb),
) -> QuizFromOut:
    return await quizmake.makeQuiz(db, user, exp, data)
