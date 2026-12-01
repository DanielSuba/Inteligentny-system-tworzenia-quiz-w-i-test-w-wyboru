import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.generation.models import GenerationJob
from app.quizzes.models import Question, Quiz

DRAFT_TTL = timedelta(hours=24)


# usuwa puste szkice starsze niz 24 h (bez pytan i bez trwajacego generowania); userId=None -> wszystkich
async def cleanup(db: AsyncSession, userId: uuid.UUID | None = None) -> int:
    busy = select(GenerationJob.id).where(
        GenerationJob.quizId == Quiz.id, GenerationJob.status.in_(["queued", "running"])
    )
    stmt = delete(Quiz).where(
        Quiz.isDraft,
        Quiz.createdAt < datetime.now(UTC) - DRAFT_TTL,
        ~exists(select(Question.id).where(Question.quizId == Quiz.id)),
        ~exists(busy),
    )
    if userId:
        stmt = stmt.where(Quiz.ownerId == userId)
    res = await db.execute(stmt.execution_options(synchronize_session=False))
    await db.commit()
    return res.rowcount or 0
