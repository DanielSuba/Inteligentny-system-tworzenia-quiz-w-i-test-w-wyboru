from datetime import UTC, datetime

from sqlalchemy import func, select, update

from app.generation.models import GenerationJob
from app.generation.stale import INTERRUPTED, STALE_AFTER, expireStale
from app.research.models import Experiment, ExperimentRun


# po restarcie API z kolejka w pamieci petle eksperymentow juz nie dzialaja: pauza, wznawia uzytkownik
async def pauseAll(db) -> None:
    await db.execute(
        update(Experiment).where(Experiment.status == "running").values(status="paused", error=INTERRUPTED)
    )
    await db.commit()


# wstrzymuje eksperymenty bez znaku zycia (awaria workera); zyje tez ten, ktorego zadanie jeszcze pisze
async def pauseStale(db) -> None:
    await expireStale(db)
    limit = datetime.now(UTC) - STALE_AFTER
    busy = (
        select(ExperimentRun.id)
        .join(GenerationJob, GenerationJob.id == ExperimentRun.jobId)
        .where(ExperimentRun.experimentId == Experiment.id, GenerationJob.status == "running")
    )
    await db.execute(
        update(Experiment)
        .where(
            Experiment.status == "running",
            func.coalesce(Experiment.heartbeatAt, Experiment.createdAt) < limit,
            ~busy.exists(),
        )
        .values(status="paused", error=INTERRUPTED)
        .execution_options(synchronize_session=False)
    )
    await db.commit()
