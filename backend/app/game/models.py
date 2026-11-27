import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Uuid, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


# jedna gra (pokoj): kod do dolaczenia, tryb, ustawienia, czas trwania
class GameSession(Base):
    __tablename__ = "game_sessions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(6), index=True)  # unikalny tylko wsrod aktywnych gier
    quizId: Mapped[uuid.UUID | None] = mapped_column("quiz_id", ForeignKey("quizzes.id", ondelete="SET NULL"))
    hostId: Mapped[uuid.UUID] = mapped_column(
        "host_id", ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    mode: Mapped[str] = mapped_column(String(16))  # kahoot / jeopardy / ...
    settings: Mapped[dict] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(10), default="lobby")  # lobby / playing / finished
    createdAt: Mapped[datetime] = mapped_column(
        "created_at", DateTime(timezone=True), server_default=func.now()
    )
    startedAt: Mapped[datetime | None] = mapped_column("started_at", DateTime(timezone=True))
    endedAt: Mapped[datetime | None] = mapped_column("ended_at", DateTime(timezone=True))


# gracz: konto albo gosc z nickiem; druzyna na przyszlosc
class Player(Base):
    __tablename__ = "players"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    gameId: Mapped[uuid.UUID] = mapped_column(
        "game_id", ForeignKey("game_sessions.id", ondelete="CASCADE"), index=True
    )
    userId: Mapped[uuid.UUID | None] = mapped_column("user_id", ForeignKey("users.id", ondelete="SET NULL"))
    nickname: Mapped[str] = mapped_column(String(24))
    tokenHash: Mapped[str] = mapped_column("token_hash", String(64), unique=True)
    teamId: Mapped[uuid.UUID | None] = mapped_column("team_id", Uuid)
    score: Mapped[int] = mapped_column(Integer, default=0)
    isHost: Mapped[bool] = mapped_column("is_host", Boolean, default=False)
    connected: Mapped[bool] = mapped_column(Boolean, default=False)


# odpowiedz gracza (pola zgodne z test_answers z etapu 6b: wspolna analiza pytan i eksport)
class PlayerAnswer(Base):
    __tablename__ = "player_answers"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    gameId: Mapped[uuid.UUID] = mapped_column(
        "game_id", ForeignKey("game_sessions.id", ondelete="CASCADE"), index=True
    )
    questionId: Mapped[uuid.UUID] = mapped_column("question_id", Uuid)  # pytanie quizu (kopia w grze)
    playerId: Mapped[uuid.UUID] = mapped_column("player_id", ForeignKey("players.id", ondelete="CASCADE"))
    position: Mapped[int] = mapped_column(Integer)
    answer: Mapped[dict] = mapped_column(JSONB)  # {"optionIds": [...]} albo {"odp": "..."}
    isCorrect: Mapped[bool] = mapped_column("is_correct", Boolean)
    points: Mapped[int] = mapped_column(Integer, default=0)
    responseMs: Mapped[int] = mapped_column("response_ms", Integer)
    gradedBy: Mapped[str] = mapped_column("graded_by", String(8), default="auto")  # auto / host
    createdAt: Mapped[datetime] = mapped_column(
        "created_at", DateTime(timezone=True), server_default=func.now()
    )
