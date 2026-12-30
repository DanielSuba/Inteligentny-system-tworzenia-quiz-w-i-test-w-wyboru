import math

from rapidfuzz import fuzz
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.embeddings import cosine, embed, usableVectors
from app.generation.models import GenerationJob
from app.sources.models import SourceChunk
from app.sources.service import chunksOf

PER_CALL_MATERIAL = 5  # pytan na jeden fragment materialu
PER_CALL_TOPIC = 10


# ile pytan w kazdej porcji (jedna porcja = jeden fragment albo temat)
def sizesOf(mode: str, count: int) -> list[int]:
    per = PER_CALL_MATERIAL if mode == "material" else PER_CALL_TOPIC
    calls = math.ceil(count / per)
    return [per] * (calls - 1) + [count - per * (calls - 1)]


# wybiera fragmenty: wedlug tematow przewodnich (embeddingi albo tekst) albo rowno z calego materialu.
# Kazdy fragment najpierw raz; powtorki dopiero, gdy fragmentow jest mniej niz wywolan
async def pickChunks(chunks: list[SourceChunk], focus: str, n: int) -> list[SourceChunk]:
    if not chunks:
        return []
    if focus.strip():
        vec = await embed([focus]) if usableVectors(chunks) else None
        if vec and len(vec[0]) == len(chunks[0].embedding):
            ranked = sorted(chunks, key=lambda c: cosine(vec[0], list(c.embedding)), reverse=True)
        else:
            ranked = sorted(
                chunks, key=lambda c: fuzz.partial_ratio(focus.lower(), c.text.lower()), reverse=True
            )
        picked = ranked[:n]
    else:
        step = len(chunks) / n
        picked = (
            [chunks[min(int(i * step), len(chunks) - 1)] for i in range(n)] if n < len(chunks) else chunks
        )
    return [picked[i % len(picked)] for i in range(n)]


# plan wywolan: lista (fragment albo None, liczba pytan)
async def plan(job: GenerationJob, db: AsyncSession) -> list[tuple[SourceChunk | None, int]]:
    sizes = sizesOf(job.sourceMode, job.params["count"])
    if job.sourceMode == "topic":
        return [(None, s) for s in sizes]
    chunks = await chunksOf(db, job.documentIds)
    fixed = job.params.get("chunkIds")
    if fixed:
        # eksperyment: stale fragmenty, te same dla kazdego modelu i strategii
        byId = {str(c.id): c for c in chunks}
        picked = [byId[i] for i in fixed]
        picked = [picked[i % len(picked)] for i in range(len(sizes))]
    else:
        picked = await pickChunks(chunks, job.params.get("focus", ""), len(sizes))
    return list(zip(picked, sizes, strict=True))
