import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, UniqueConstraint, Uuid, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


# test z linku: zamrozona kopia pytan quizu i osobny token (/test/<token>)
class QuizTest(Base):
    __tablename__ = "quiz_tests"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    quizId: Mapped[uuid.UUID] = mapped_column(
        "quiz_id", ForeignKey("quizzes.id", ondelete="CASCADE"), index=True
    )
    ownerId: Mapped[uuid.UUID] = mapped_column(
        "owner_id", ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token: Mapped[str] = mapped_column(String(32), unique=True)
    title: Mapped[str] = mapped_column(String(120))
    settings: Mapped[dict] = mapped_column(JSONB, default=dict)  # showAnswers: poprawne po zakonczeniu
    questions: Mapped[list] = mapped_column(JSONB)  # kopia pytan z chwili utworzenia testu
    status: Mapped[str] = mapped_column(String(8), default="open")  # open / closed
    createdAt: Mapped[datetime] = mapped_column(
        "created_at", DateTime(timezone=True), server_default=func.now()
    )
    closedAt: Mapped[datetime | None] = mapped_column("closed_at", DateTime(timezone=True))


# jedno podejscie uczestnika (gosc z nickiem albo zalogowany)
class TestAttempt(Base):
    __test__ = False  # nie jest klasa testow pytest
    __tablename__ = "test_attempts"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    testId: Mapped[uuid.UUID] = mapped_column(
        "test_id", ForeignKey("quiz_tests.id", ondelete="CASCADE"), index=True
    )
    userId: Mapped[uuid.UUID | None] = mapped_column("user_id", ForeignKey("users.id", ondelete="SET NULL"))
    nickname: Mapped[str] = mapped_column(String(24))
    # skrot tokenu podejscia (sam token jest tylko w przegladarce uczestnika)
    tokenHash: Mapped[str] = mapped_column("token_hash", String(64), unique=True)
    # kolejnosc losowana dla podejscia: {"questions": [id...], "options": {id pytania: [id opcji...]}}
    order: Mapped[dict] = mapped_column(JSONB)
    position: Mapped[int] = mapped_column(Integer, default=0)  # numer biezacego pytania
    servedAt: Mapped[datetime | None] = mapped_column("served_at", DateTime(timezone=True))
    consentAt: Mapped[datetime] = mapped_column("consent_at", DateTime(timezone=True))
    startedAt: Mapped[datetime] = mapped_column(
        "started_at", DateTime(timezone=True), server_default=func.now()
    )
    finishedAt: Mapped[datetime | None] = mapped_column("finished_at", DateTime(timezone=True))
    score: Mapped[int] = mapped_column(Integer, default=0)
    maxScore: Mapped[int] = mapped_column("max_score", Integer)


# odpowiedz na jedno pytanie (pola zgodne z player_answers z etapu 7)
class TestAnswer(Base):
    __test__ = False  # nie jest klasa testow pytest
    __tablename__ = "test_answers"
    __table_args__ = (UniqueConstraint("attempt_id", "question_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    attemptId: Mapped[uuid.UUID] = mapped_column(
        "attempt_id", ForeignKey("test_attempts.id", ondelete="CASCADE"), index=True
    )
    questionId: Mapped[uuid.UUID] = mapped_column("question_id", Uuid)  # id z kopii (pytanie quizu)
    position: Mapped[int] = mapped_column(Integer)
    answer: Mapped[dict] = mapped_column(JSONB)  # {"optionIds": [...]} albo {"odp": "..."}
    isCorrect: Mapped[bool] = mapped_column("is_correct", Boolean)
    responseMs: Mapped[int] = mapped_column("response_ms", Integer)
    createdAt: Mapped[datetime] = mapped_column(
        "created_at", DateTime(timezone=True), server_default=func.now()
    )
