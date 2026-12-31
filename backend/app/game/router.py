import io
import uuid

import segno
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import getCurrentUser, getOptionalUser
from app.auth.models import User
from app.common.ratelimit import rateLimit
from app.common.storage import Storage, getStorage
from app.config import getSettings
from app.db.session import getDb
from app.game.engine import GameError
from app.game.events import EventsSchema
from app.game.manager import manager
from app.game.questions import gameQuestions
from app.game.schemas import GameCreated, GameIn, GameInfo, JoinIn, JoinOut
from app.learn.service import quizForLearning
from app.modes.registry import factsOf, isAvailable
from app.quizzes.service import authorName

router = APIRouter(tags=["games"])

# kod bledu gry -> status HTTP
STATUS = {"game_not_found": 404, "player_not_found": 404, "invalid_nickname": 422}


def fail(e: GameError) -> HTTPException:
    return HTTPException(STATUS.get(e.code, 409), e.code)


# nowa gra z quizu (wlasny, publiczny albo z linku); host moze tez grac
@router.post("/games", status_code=201)
async def createGame(
    data: GameIn,
    user: User = Depends(getCurrentUser),
    db: AsyncSession = Depends(getDb),
    store: Storage = Depends(getStorage),
) -> GameCreated:
    try:
        quizId = uuid.UUID(data.quizId)
    except ValueError:
        raise HTTPException(404, "quiz_not_found") from None
    quiz = await quizForLearning(db, user, quizId, data.token)
    if not isAvailable(factsOf(quiz.questions), quiz.disabledModes or [], data.mode):
        raise HTTPException(409, "mode_unavailable")
    questions = gameQuestions(quiz, data.settings, store)
    e = await manager.create(str(user.id), str(quiz.id), quiz.title, data.mode, data.settings, questions)
    hostToken = None
    if data.settings.hostPlays:
        _, hostToken = await manager.join(
            e.state.code, await authorName(db, user.id), str(user.id), isHost=True
        )
    return GameCreated(code=e.state.code, hostToken=hostToken)


@router.get("/games/{code}")
async def gameInfo(code: str) -> GameInfo:
    try:
        e = manager.get(code)
        g = e.state
    except GameError as ex:
        raise fail(ex) from None
    players = len([p for p in g.players.values() if not p.kicked and not p.isHost])
    return GameInfo(
        code=g.code,
        mode=g.mode,
        title=g.title,
        phase=g.phase,
        players=players,
        maxPlayers=g.cfg.maxPlayers,
        joinable=(g.phase == "lobby" or (e.joinLate and g.phase != "finished"))
        and players < g.cfg.maxPlayers,
    )


# dolaczenie: gosc podaje nick, zalogowany gra pod nazwa z profilu; limit prob z jednego adresu
@router.post("/games/{code}/join", status_code=201, dependencies=[Depends(rateLimit("game-join", 30, 600))])
async def joinGame(
    code: str,
    data: JoinIn,
    user: User | None = Depends(getOptionalUser),
    db: AsyncSession = Depends(getDb),
) -> JoinOut:
    nick = await authorName(db, user.id) if user else data.nickname
    try:
        p, raw = await manager.join(code, nick, str(user.id) if user else None)
    except GameError as e:
        raise fail(e) from None
    return JoinOut(playerToken=raw, playerId=p.id)


# kod QR z linkiem do dolaczenia (lobby na wspolnym ekranie)
@router.get("/games/{code}/qr.svg")
async def gameQr(code: str) -> Response:
    try:
        manager.get(code)
    except GameError as e:
        raise fail(e) from None
    out = io.BytesIO()
    segno.make(f"{getSettings().frontendUrl}/join/{code}", error="m").save(
        out, kind="svg", scale=8, border=2, dark="#000", light="#fff"
    )
    return Response(out.getvalue(), media_type="image/svg+xml")


# wzorzec zdarzen gry: tylko po to, zeby modele trafily do OpenAPI i do typow TypeScript (npm run types)
@router.get("/games-schema", response_model=EventsSchema, include_in_schema=True)
async def eventsSchema():
    raise HTTPException(404, "not_found")
