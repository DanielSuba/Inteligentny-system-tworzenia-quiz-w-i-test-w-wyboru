import csv
import io
import json
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.generation.models import GenerationJob
from app.linktest.models import QuizTest
from app.linktest.service import finishedData

COLUMNS = [
    "test_id",
    "attempt_id",
    "finished",
    "total_score",
    "max_score",
    "question_id",
    "position",
    "question_type",
    "question_text",
    "answer",
    "is_correct",
    "response_ms",
    "answered_at",
    "origin",
    "generation_job_id",
    "model",
    "provider",
    "strategy",
    "source_mode",
    "prompt_version",
    "source_chunk_id",
    "generated_question_id",
]


# CSV do analizy: jeden wiersz = jedna odpowiedz, z pochodzeniem pytania (model, strategia, fragment)
async def toCsv(db: AsyncSession, t: QuizTest) -> str:
    attempts, answers = await finishedData(db, t)
    byAttempt = {a.id: a for a in attempts}
    byQuestion = {q["id"]: q for q in t.questions}
    jobIds = {uuid.UUID(q["generationJobId"]) for q in t.questions if q.get("generationJobId")}
    jobs = {}
    if jobIds:
        rows = await db.scalars(select(GenerationJob).where(GenerationJob.id.in_(jobIds)))
        jobs = {str(j.id): j for j in rows.all()}

    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(COLUMNS)
    for r in answers:
        a = byAttempt[r.attemptId]
        q = byQuestion.get(str(r.questionId), {})
        job = jobs.get(q.get("generationJobId") or "")
        w.writerow(
            [
                t.id,
                a.id,
                int(a.finishedAt is not None),
                a.score,
                a.maxScore,
                r.questionId,
                r.position,
                q.get("type", ""),
                q.get("text", ""),
                json.dumps(r.answer, ensure_ascii=False),
                int(r.isCorrect),
                r.responseMs,
                r.createdAt.isoformat(),
                q.get("origin", ""),
                q.get("generationJobId") or "",
                job.model if job else "",
                job.provider if job else "",
                job.strategy if job else "",
                job.sourceMode if job else "",
                job.promptVersion if job else "",
                q.get("sourceChunkId") or "",
                q.get("generatedQuestionId") or "",
            ]
        )
    return out.getvalue()
