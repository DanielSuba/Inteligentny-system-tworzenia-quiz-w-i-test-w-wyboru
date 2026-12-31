import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import getCurrentUser
from app.auth.models import User
from app.common.storage import Storage, getStorage
from app.db.session import getDb
from app.game.jeopardy import layout
from app.game.jeopardy.schemas import BoardDraft, JeopardyIn
from app.game.manager import manager
from app.game.questions import boardQuestions
from app.game.schemas import GameCreated
from app.learn.service import quizForLearning
from app.modes.registry import factsOf, isAvailable
from app.quizzes.models import Question, Quiz
from app.quizzes.service import authorName

router = APIRouter(prefix="/jeopardy", tags=["games"])


async def playable(db: AsyncSession, user: User, quizId: str, token: str | None) -> Quiz:
    try:
        qid = uuid.UUID(quizId)
    except ValueError:
        raise HTTPException(404, "quiz_not_found") from None
    quiz = await quizForLearning(db, user, qid, token)
    if not isAvailable(factsOf(quiz.questions), quiz.disabledModes or [], "jeopardy"):
        raise HTTPException(409, "mode_unavailable")
    return quiz


# inne quizy, z ktorych pochodza pytania na planszy; niedostepne dla uzytkownika sa pomijane
async def extraQuizzes(db: AsyncSession, user: User, main: Quiz, questionIds: list[str]) -> list[Quiz]:
    known = layout.questionIds([main])
    ids = []
    for x in set(questionIds) - known:
        try:
            ids.append(uuid.UUID(x))
        except ValueError:
            continue
    if not ids:
        return []
    out = []
    for quizId in await db.scalars(select(Question.quizId).where(Question.id.in_(ids)).distinct()):
        try:
            out.append(await playable(db, user, str(quizId), None))
        except HTTPException:
            continue
    return sorted(out, key=lambda x: x.title)


# plansza do ulozenia przed gra: zapisana wczesniej albo zaproponowana z kategorii i trudnosci
@router.get("/{quizId}/board")
async def getBoard(
    quizId: str,
    token: str | None = None,
    fresh: bool = False,  # od nowa, bez zapisanego ukladu
    user: User = Depends(getCurrentUser),
    db: AsyncSession = Depends(getDb),
) -> BoardDraft:
    quiz = await playable(db, user, quizId, token)
    extra = [] if fresh else await extraQuizzes(db, user, quiz, layout.savedIds(quiz))
    return layout.draft(quiz, quiz.ownerId == user.id, fresh, extra)


# nowa gra, takze z pytaniami z kilku quizow; uklad planszy zapisuje sie w quizie autora
@router.post("/games", status_code=201)
async def createJeopardy(
    data: JeopardyIn,
    user: User = Depends(getCurrentUser),
    db: AsyncSession = Depends(getDb),
    store: Storage = Depends(getStorage),
) -> GameCreated:
    quiz = await playable(db, user, data.quizId, data.token)
    wanted = [t.questionId for c in data.board.categories for t in c.tiles]
    quizzes = [quiz, *await extraQuizzes(db, user, quiz, wanted)]
    if not layout.fits(quizzes, data.board):
        raise HTTPException(409, "board_outdated")
    questions = boardQuestions(quizzes, data.board, store)
    nick = await authorName(db, user.id)
    userId, quizId, title = str(user.id), str(quiz.id), quiz.title
    if quiz.ownerId == user.id:
        quiz.jeopardyBoard = layout.toSave(quiz, data.board)
        await db.commit()
    e = await manager.create(userId, quizId, title, "jeopardy", data.settings, questions)
    hostToken = None
    if data.settings.hostPlays:
        _, hostToken = await manager.join(e.state.code, nick, userId, isHost=True)
    return GameCreated(code=e.state.code, hostToken=hostToken)
