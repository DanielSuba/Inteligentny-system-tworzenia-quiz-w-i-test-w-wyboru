from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import lazyload

from app.auth.deps import getCurrentUser
from app.auth.models import User
from app.common.storage import Storage, getStorage
from app.db.session import getDb
from app.modes.registry import BY_ID, MODES, factsFor, isAvailable
from app.modes.schemas import ModeOut
from app.quizzes import service as quizzes
from app.quizzes.convert import quizOut
from app.quizzes.models import Quiz
from app.quizzes.schemas import QuizOut

router = APIRouter(tags=["modes"])


class PlayList(BaseModel):
    quizzes: list[QuizOut]
    hidden: int  # ile quizow pominieto (niezgodne albo wylaczone przez autora)


LIMIT = 50


@router.get("/modes")
async def listModes() -> list[ModeOut]:
    return [ModeOut(id=m.id, ready=m.ready, ownerOnly=m.ownerOnly) for m in MODES]


# quizy, ktorymi mozna zagrac w tryb: wlasne i publiczne, zgodne i niewylaczone przez autora
@router.get("/play/{modeId}/quizzes")
async def playableQuizzes(
    modeId: str,
    q: str = "",
    user: User = Depends(getCurrentUser),
    db: AsyncSession = Depends(getDb),
    store: Storage = Depends(getStorage),
) -> PlayList:
    if modeId not in BY_ID:
        raise HTTPException(404, "mode_not_found")
    stmt = (
        select(Quiz)
        .options(lazyload(Quiz.questions))
        .where(
            Quiz.ownerId == user.id
            if BY_ID[modeId].ownerOnly
            else or_(Quiz.ownerId == user.id, Quiz.visibility == "public")
        )
        .order_by((Quiz.ownerId == user.id).desc(), Quiz.updatedAt.desc())
        .limit(200)
    )
    if q.strip():
        stmt = stmt.where(Quiz.title.ilike(f"%{q.strip()}%"))
    found = list((await db.scalars(stmt)).all())
    facts = await factsFor(db, [x.id for x in found])
    ok = [x for x in found if isAvailable(facts[x.id], x.disabledModes or [], modeId)]
    names: dict = {}
    out: list[QuizOut] = []
    for quiz in ok[:LIMIT]:
        if quiz.ownerId not in names:
            names[quiz.ownerId] = await quizzes.authorName(db, quiz.ownerId)
        out.append(quizOut(quiz, user, names[quiz.ownerId], facts[quiz.id], store))
    return PlayList(quizzes=out, hidden=len(found) - len(ok))
