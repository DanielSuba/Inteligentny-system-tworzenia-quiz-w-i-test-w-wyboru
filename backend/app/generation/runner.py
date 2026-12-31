import time
import uuid
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.embeddings import embed
from app.common.safety import redact
from app.db.session import makeSession
from app.generation import checks
from app.generation.calls import Asker, keyFor
from app.generation.chunks import plan
from app.generation.llm import CallError
from app.generation.models import GeneratedQuestion, GenerationJob
from app.generation.strategies import STRATEGIES, GenRequest, Made
from app.quizzes.models import Question
from app.sources.models import SourceChunk


# zapisuje jedno pytanie z wynikami sprawdzen (cytat, duplikat, reguly typu)
# copyCheck: czy szukac pytan przepisanych z przykladow few-shot
async def store(
    db: AsyncSession, job: GenerationJob, idx: int, m: Made, chunk, known: list, copyCheck: bool = True
):
    q = m.question
    _, errors = checks.toQuestionIn(q)
    grounded = score = None
    if chunk is not None:
        grounded, score = checks.grounding(q.get("sourceQuote", ""), chunk.text)
    if copyCheck and checks.copiedExample(q, grounded):
        errors = [*errors, checks.COPIED]
    vec = (await embed([q.get("question", "")]) or [None])[0]
    dup = checks.findDuplicate(q.get("question", ""), vec, known)
    known.append((q.get("question", ""), vec))
    g = GeneratedQuestion(
        jobId=job.id,
        idx=idx,
        chunkId=chunk.id if chunk else None,
        callId=m.callId,
        parsed=q,
        grounded=grounded,
        groundingScore=score,
        duplicateOf=dup[:500] if dup else None,
        validationErrors=errors,
    )
    db.add(g)
    return g


def requestOf(job: GenerationJob, count: int, avoid: list[str]) -> GenRequest:
    p = job.params
    return GenRequest(
        count,
        p["types"],
        p["difficulty"],
        p["language"],
        p.get("focus", ""),
        p.get("topic", ""),
        avoid=avoid,
        rounds=p.get("rounds", 1),
    )


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@ Glowna petla zadania @@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


# zajmuje zadanie z kolejki; False, gdy ktos juz je wykonuje
async def claim(db: AsyncSession, jobId: uuid.UUID) -> bool:
    res = await db.execute(
        update(GenerationJob)
        .where(GenerationJob.id == jobId, GenerationJob.status == "queued")
        .values(status="running", heartbeatAt=datetime.now(UTC))
    )
    await db.commit()
    return res.rowcount == 1


async def runJob(jobId: uuid.UUID) -> None:
    async with makeSession() as db:
        if not await claim(db, jobId):
            return
        job = await db.get(GenerationJob, jobId)
        start = time.monotonic()
        try:
            await generateAll(db, job)
        except Exception as e:
            await db.rollback()
            job = await db.get(GenerationJob, jobId, populate_existing=True)
            job.status, job.error = "error", redact(str(e))[:1000]
            job.apiFailures += 1
        job.durationMs = int((time.monotonic() - start) * 1000)
        job.finishedAt = datetime.now(UTC)
        job.progress = 100
        await db.commit()


async def generateAll(db: AsyncSession, job: GenerationJob) -> None:
    await keyFor(db, job.userId, job.provider)  # brak klucza: blad od razu, bez liczenia prob
    strategy = STRATEGIES[job.strategy]
    steps = await plan(job, db)
    ask = Asker(db, job)
    # pytania, ktore juz sa w quizie: do szukania duplikatow, a z tego samego fragmentu takze do promptu
    rows = []
    if job.quizId:
        found = await db.execute(
            select(Question.text, Question.sourceChunkId).where(Question.quizId == job.quizId)
        )
        rows = list(found.all())
    known = [(text, None) for text, _ in rows]
    asked: dict = {}
    for text, chunkId in rows:
        asked.setdefault(chunkId, []).append(text)
    if job.sourceMode == "topic":
        asked = {None: []}

    idx, failures, total = 0, [], max(1, sum(size for _, size in steps))
    for chunk, size in steps:
        base = idx

        # postep na biezaco: gotowe pytania z calego zadania (strumien z modelu)
        async def onProgress(done: int, base=base, size=size) -> None:
            job.progress = min(99, round(100 * (base + min(done, size)) / total))
            job.heartbeatAt = datetime.now(UTC)
            await db.commit()

        source = chunk.id if chunk else None
        ask.chunk, ask.avoid = chunk, list(asked.get(source, []))
        req = requestOf(job, size, ask.avoid)
        try:
            items = await strategy.generate(ask, req, chunk.text if chunk else None, onProgress)
        except CallError as e:
            failures.append(str(e)[:300])
            if e.attempts[-1].status == "api_error":
                job.apiFailures += 1
            await db.commit()
            continue
        for m in items:
            await store(db, job, idx, m, chunk, known)
            asked.setdefault(source, []).append(m.question.get("question", ""))
            idx += 1
        job.progress = min(99, round(100 * idx / total))
        job.heartbeatAt = datetime.now(UTC)
        await db.commit()
    job.error = "; ".join(failures) or None
    job.status = "done" if idx else "error"


# nowa wersja jednego pytania (ten sam fragment materialu); stare oznaczane jako zastapione
async def regenerateOne(db: AsyncSession, job: GenerationJob, old: GeneratedQuestion) -> GeneratedQuestion:
    chunk = await db.get(SourceChunk, old.chunkId) if old.chunkId else None
    rows = (await db.scalars(select(GeneratedQuestion).where(GeneratedQuestion.jobId == job.id))).all()
    others = [g for g in rows if g.id != old.id and g.status != "replaced"]
    # model widzi stare pytanie i sasiednie z tego samego fragmentu, zeby ich nie powtorzyc
    near = [g for g in rows if g.chunkId == old.chunkId]
    ask = Asker(db, job, only="regenerate")
    ask.chunk, ask.avoid = chunk, [g.parsed.get("question", "") for g in sorted(near, key=lambda g: g.idx)]
    req = requestOf(job, 1, ask.avoid)
    items = await STRATEGIES[job.strategy].generate(ask, req, chunk.text if chunk else None)
    if not items:
        raise RuntimeError("model_error")
    known = [(g.parsed.get("question", ""), None) for g in others]
    new = await store(db, job, max(g.idx for g in rows) + 1, items[0], chunk, known)
    old.status = "replaced"
    await db.commit()
    return new
