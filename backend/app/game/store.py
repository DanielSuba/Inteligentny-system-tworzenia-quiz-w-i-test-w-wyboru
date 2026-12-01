import uuid
from datetime import UTC, datetime

from sqlalchemy import update

from app.db.session import makeSession
from app.game.models import GameSession, Player, PlayerAnswer
from app.game.state import GameState, PlayerState


# zapis do bazy: sesja gry, gracze, odpowiedzi (stan biezacy zyje w pamieci i w Redisie)
async def saveSession(g: GameState) -> None:
    async with makeSession() as db:
        db.add(
            GameSession(
                id=uuid.UUID(g.id),
                code=g.code,
                quizId=uuid.UUID(g.quizId) if g.quizId else None,
                hostId=uuid.UUID(g.hostId),
                mode=g.mode,
                settings=g.settings,
                status="lobby",
            )
        )
        await db.commit()


async def savePlayer(g: GameState, p: PlayerState) -> None:
    async with makeSession() as db:
        db.add(
            Player(
                id=uuid.UUID(p.id),
                gameId=uuid.UUID(g.id),
                userId=uuid.UUID(p.userId) if p.userId else None,
                nickname=p.nickname,
                tokenHash=p.tokenHash,
                isHost=p.isHost,
                score=0,
                connected=False,
            )
        )
        await db.commit()


# odpowiedzi na biezace pytanie (po ujawnieniu, z punktami)
async def saveAnswers(g: GameState) -> None:
    q = g.question
    rows = g.current().values()
    if not q or not rows:
        return
    byKey = {o["key"]: o["sourceId"] for o in q["options"]}
    async with makeSession() as db:
        for a in rows:
            if q["type"] == "open":
                stored = {"odp": a.odp}
            elif q["type"] == "match":
                stored = {"matches": {byKey[k]: v for k, v in a.matches.items()}, "fraction": a.fraction}
            else:
                stored = {"optionIds": [byKey[k] for k in a.optionKeys]}
            db.add(
                PlayerAnswer(
                    gameId=uuid.UUID(g.id),
                    questionId=uuid.UUID(q["sourceId"]),
                    playerId=uuid.UUID(a.playerId),
                    position=g.index,
                    answer=stored,
                    isCorrect=a.correct,
                    points=a.points,
                    responseMs=a.ms,
                    gradedBy=a.gradedBy,
                )
            )
        await db.commit()


async def saveStatus(g: GameState, status: str) -> None:
    values = {"status": status}
    if status == "playing":
        values["startedAt"] = datetime.now(UTC)
    if status == "finished":
        values["endedAt"] = datetime.now(UTC)
    async with makeSession() as db:
        await db.execute(update(GameSession).where(GameSession.id == uuid.UUID(g.id)).values(**values))
        await db.commit()


# koniec gry: wyniki graczy i status
async def saveEnd(g: GameState) -> None:
    async with makeSession() as db:
        for p in g.players.values():
            await db.execute(update(Player).where(Player.id == uuid.UUID(p.id)).values(score=p.score))
        await db.commit()
    await saveStatus(g, "finished")
