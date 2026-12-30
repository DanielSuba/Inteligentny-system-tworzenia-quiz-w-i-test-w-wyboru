import random
import uuid
from collections import defaultdict
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.research.dataset import Row, chunkTexts, questionsOf
from app.research.judge import shown
from app.research.models import Experiment, HumanRating
from app.research.rubric import cleanScores, hasDistractors
from app.research.schemas import BlindQuestion, RatingIn, RatingState, SampleIn

REPEAT_AFTER = timedelta(days=14)  # ponowna ocena tego samego pytania najwczesniej po dwoch tygodniach


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@ Proba @@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


# proba warstwowa: po rowno z kazdej pary (konfiguracja, zrodlo), w losowej kolejnosci
def stratified(rows: list[Row], size: int, rng: random.Random) -> list[uuid.UUID]:
    strata = defaultdict(list)
    for r in rows:
        strata[(r.job.provider, r.job.model, r.job.strategy, r.source["key"])].append(r.g.id)
    groups = list(strata.values())
    for g in groups:
        rng.shuffle(g)
    rng.shuffle(groups)
    picked: list[uuid.UUID] = []
    while len(picked) < size and any(groups):
        for g in groups:
            if g and len(picked) < size:
                picked.append(g.pop())
    rng.shuffle(picked)
    return picked


async def draw(db: AsyncSession, exp: Experiment, data: SampleIn) -> None:
    if exp.sample and await ratingsOf(db, exp, exp.ownerId):
        raise HTTPException(409, "sample_rated")  # nowa proba skasowalaby sens zrobionych ocen
    rows = await questionsOf(db, exp)
    if not rows:
        raise HTTPException(409, "no_questions")
    rng = random.Random()
    picked = [str(i) for i in stratified(rows, data.size, rng)]
    exp.sample = picked
    exp.resample = rng.sample(picked, min(data.repeat, len(picked)))
    await db.commit()


# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$
# $$$$$$$$$$$$$$ Ocenianie $$$$$$$$$$$$$$$
# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$


# oceny proby: (id pytania, runda) -> ocena
async def ratingsOf(db: AsyncSession, exp: Experiment, raterId: uuid.UUID) -> dict:
    ids = [uuid.UUID(i) for i in exp.sample]
    rows = await db.scalars(
        select(HumanRating).where(HumanRating.questionId.in_(ids), HumanRating.raterId == raterId)
    )
    return {(str(r.questionId), r.round): r for r in rows}


# co teraz ocenic: najpierw pierwsza runda, potem powtorki, ktorym minely dwa tygodnie
def nextUp(exp: Experiment, done: dict, now: datetime) -> tuple[int, str | None, datetime | None]:
    left = next((i for i in exp.sample if (i, 1) not in done), None)
    if left:
        return 1, left, None
    waiting = [i for i in exp.resample if (i, 2) not in done]
    due = {i: done[(i, 1)].createdAt + REPEAT_AFTER for i in waiting}
    ready = next((i for i in waiting if due[i] <= now), None)
    return 2, ready, None if ready or not due else min(due.values())


async def state(db: AsyncSession, exp: Experiment, user: User) -> RatingState:
    if not exp.sample:
        raise HTTPException(409, "no_sample")
    done = await ratingsOf(db, exp, user.id)
    round, qid, nextAt = nextUp(exp, done, datetime.now(UTC))
    ids = exp.sample if round == 1 else exp.resample
    return RatingState(
        round=round,
        done=sum((i, round) in done for i in ids),
        total=len(ids),
        question=await blind(db, exp, qid) if qid else None,
        nextAt=nextAt,
    )


# pytanie bez zadnej wskazowki, skad pochodzi
async def blind(db: AsyncSession, exp: Experiment, qid: str) -> BlindQuestion:
    row = next((r for r in await questionsOf(db, exp) if str(r.g.id) == qid), None)
    if not row:
        raise HTTPException(404, "question_not_found")
    p = shown(row.g.parsed)
    texts = await chunkTexts(db, {row.g.chunkId}) if row.g.chunkId else {}
    return BlindQuestion(
        id=row.g.id,
        type=p.get("type", ""),
        question=p.get("question", ""),
        options=p["options"],
        buckets=p.get("buckets", []),
        acceptedAnswers=p.get("acceptedAnswers", []),
        explanation=p.get("explanation", ""),
        sourceQuote=p.get("sourceQuote", ""),
        material=texts.get(row.g.chunkId),
        topic=row.source.get("topic"),
        hasDistractors=hasDistractors(p.get("type", "")),
    )


# zapis oceny; runde ustala serwer, oceniac mozna tylko pytanie, ktore jest teraz na kolei
async def save(db: AsyncSession, exp: Experiment, user: User, data: RatingIn) -> RatingState:
    done = await ratingsOf(db, exp, user.id)
    round, qid, _ = nextUp(exp, done, datetime.now(UTC))
    if qid != str(data.questionId):
        raise HTTPException(409, "already_rated")
    row = next((r for r in await questionsOf(db, exp) if r.g.id == data.questionId), None)
    if not row:
        raise HTTPException(404, "question_not_found")
    kind = row.g.parsed.get("type", "")
    if hasDistractors(kind) and data.distractors == 0:
        raise HTTPException(422, "distractors_required")
    db.add(
        HumanRating(
            questionId=data.questionId,
            raterId=user.id,
            round=round,
            scores=cleanScores(data, kind),
            decision=data.decision,
            durationMs=data.durationMs,
        )
    )
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "already_rated") from None
    return await state(db, await db.get(Experiment, exp.id, populate_existing=True), user)
