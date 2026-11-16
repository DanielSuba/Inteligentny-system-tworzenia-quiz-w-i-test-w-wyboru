from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.learn import algo
from app.learn.models import LearningProgress, LearnSettings
from app.quizzes.models import Quiz


# ustawienia ucznia w quizie (domyslne, jesli jeszcze nie zapisal)
async def getSetup(db: AsyncSession, user: User, quiz: Quiz) -> algo.Setup:
    row = await db.get(LearnSettings, (user.id, quiz.id))
    return algo.Setup(row.boxes, row.chance) if row else algo.Setup()


# zapis ustawien; mniej pudelek = pytania z wyzszych pudelek trafiaja do ostatniego (postep zostaje)
async def saveSetup(db: AsyncSession, user: User, quiz: Quiz, setup: algo.Setup) -> algo.Setup:
    row = await db.get(LearnSettings, (user.id, quiz.id))
    if not row:
        row = LearnSettings(userId=user.id, quizId=quiz.id)
        db.add(row)
    row.boxes, row.chance = setup.boxes, setup.chance
    ids = [q.id for q in quiz.questions]
    if ids:
        await db.execute(
            update(LearningProgress)
            .where(
                LearningProgress.userId == user.id,
                LearningProgress.questionId.in_(ids),
                LearningProgress.box > setup.boxes,
            )
            .values(box=setup.boxes)
        )
    await db.commit()
    return setup
