import asyncio
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.common.storage import getStorage
from app.external.parse import clean, readFile
from app.external.prompts import templateHash
from app.external.schemas import ImportIn
from app.generation import checks
from app.generation.models import GenerationCall, GenerationJob
from app.generation.runner import store
from app.generation.strategies import Made
from app.media import linkcheck
from app.media import service as mediaService
from app.media.schemas import MediaLinkIn
from app.quizzes.models import Question
from app.sources.models import SourceChunk
from app.sources.service import chunksOf

EXTERNAL = "external"  # dostawca, strategia i pochodzenie pytan z zewnetrznego czatu


# fragment materialu, w ktorym jest cytat (albo najbardziej podobny)
def bestChunk(quote: str, chunks: list[SourceChunk]) -> SourceChunk:
    q = checks.norm(quote)
    if len(q) >= 8:
        for c in chunks:
            if q in checks.norm(c.text):
                return c
    return max(chunks, key=lambda c: checks.grounding(quote, c.text)[1])


# sprawdza linki do mediow; dzialajace zapisuje jako media uzytkownika (item), przy zlych zostaje kod bledu
async def addMedia(db: AsyncSession, user: User, questions: list[dict]) -> None:
    withMedia = []
    for q in questions:
        if q["media"]:
            withMedia.append(q["media"])
        else:
            del q["media"]
    found = await linkcheck.checkLinks([(m["kind"], m["url"]) for m in withMedia])
    for m, link in zip(withMedia, found, strict=True):
        m["title"], m["error"] = clean(link.title), link.error
        m["unverified"] = link.unverified
        if link.error is None:
            data = MediaLinkIn(kind=m["kind"], url=link.url, startS=m["startS"], endS=m["endS"])
            row = mediaService.fromLink(user, data)
            db.add(row)
            m["item"] = mediaService.toOut(row, getStorage()).model_dump(mode="json")


# zapisuje pytania z pliku jako zakonczone zadanie generowania: dalej idzie zwykla recenzja.
# BadFile (nic nie zapisane), gdy plik nie pasuje do formatu
async def importFile(db: AsyncSession, user: User, data: ImportIn) -> GenerationJob:
    questions = [q.model_dump() for q in readFile(data.text)]
    await addMedia(db, user, questions)
    model = data.model.strip() or EXTERNAL
    now = datetime.now(UTC)
    job = GenerationJob(
        id=uuid.uuid4(),
        userId=user.id,
        quizId=data.quizId,
        sourceMode="material" if data.documentIds else "topic",
        strategy=EXTERNAL,
        provider=EXTERNAL,
        model=model,
        keySource=EXTERNAL,
        promptVersion="external.v1",
        promptHash=templateHash(),
        params={
            "count": len(questions),
            "types": sorted({q["type"] for q in questions}),
            "topic": data.topic.strip(),
        },
        documentIds=data.documentIds,
        status="done",
        progress=100,
        calls=1,
        finishedAt=now,
    )
    # surowa odpowiedz czatu, tak jak przy generowaniu w aplikacji
    call = GenerationCall(
        id=uuid.uuid4(),
        jobId=job.id,
        idx=0,
        step="questions",
        attempt=1,
        kind="import",
        provider=EXTERNAL,
        model=model,
        promptHash=job.promptHash,
        avoid=[],
        rawText=clean(data.text),
        status="ok",
    )
    db.add(job)
    await db.flush()
    db.add(call)
    await db.flush()

    chunks = await chunksOf(db, data.documentIds) if data.documentIds else []
    known = [(t, None) for t in await db.scalars(select(Question.text).where(Question.quizId == data.quizId))]
    for i, q in enumerate(questions):
        # porownywanie z dlugim materialem trwa, wiec poza petla zdarzen
        chunk = await asyncio.to_thread(bestChunk, q["sourceQuote"], chunks) if chunks else None
        g = await store(db, job, i, Made(q, call.id), chunk, known, copyCheck=False)
        if g.grounded is False:
            g.chunkId = None  # cytatu nie ma: nie pokazujemy przypadkowego fragmentu
    await db.commit()
    return job
