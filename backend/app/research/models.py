import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


# eksperyment: zrodla x modele x strategie x powtorzenia; stale fragmenty materialu zapisane w config
class Experiment(Base):
    __tablename__ = "experiments"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    ownerId: Mapped[uuid.UUID] = mapped_column(
        "owner_id", ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(String(1000), default="")
    config: Mapped[dict] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(10), default="ready")  # ready/running/paused/done
    activity: Mapped[str] = mapped_column(String(10), default="generate")  # generate / judge
    error: Mapped[str | None] = mapped_column(String(300))  # powod pauzy
    judges: Mapped[list] = mapped_column(JSONB, default=list)  # [{provider, model}]
    # proba do oceny czlowieka (id pytan w kolejnosci losowej) i pytania do ponownej oceny
    sample: Mapped[list] = mapped_column(JSONB, default=list)
    resample: Mapped[list] = mapped_column(JSONB, default=list)
    # zmieniany przy kazdym starcie: stara petla po pauzie i wznowieniu sama sie konczy
    runToken: Mapped[uuid.UUID | None] = mapped_column("run_token")
    heartbeatAt: Mapped[datetime | None] = mapped_column("heartbeat_at", DateTime(timezone=True))
    createdAt: Mapped[datetime] = mapped_column(
        "created_at", DateTime(timezone=True), server_default=func.now()
    )
    finishedAt: Mapped[datetime | None] = mapped_column("finished_at", DateTime(timezone=True))


# jedno zadanie generowania w eksperymencie; ponowione dostaje nowy wiersz, stary zostaje jako zastapiony
class ExperimentRun(Base):
    __tablename__ = "experiment_runs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    experimentId: Mapped[uuid.UUID] = mapped_column(
        "experiment_id", ForeignKey("experiments.id", ondelete="CASCADE"), index=True
    )
    jobId: Mapped[uuid.UUID] = mapped_column(
        "generation_job_id", ForeignKey("generation_jobs.id", ondelete="CASCADE"), unique=True
    )
    position: Mapped[int] = mapped_column(Integer)
    sourceKey: Mapped[str] = mapped_column("source_key", String(8))  # s1, s2... (config.sources)
    repetition: Mapped[int] = mapped_column(SmallInteger)
    superseded: Mapped[bool] = mapped_column(Boolean, default=False)


# pytanie celowo bledne, do sprawdzenia sedziego; osobna tabela, zeby nie weszlo do wynikow modeli
class ControlQuestion(Base):
    __tablename__ = "control_questions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    experimentId: Mapped[uuid.UUID] = mapped_column(
        "experiment_id", ForeignKey("experiments.id", ondelete="CASCADE"), index=True
    )
    errorType: Mapped[str] = mapped_column("error_type", String(16))
    note: Mapped[str] = mapped_column(String(300), default="")
    parsed: Mapped[dict] = mapped_column(JSONB)
    # zrodlo pokazywane sedziemu: fragment materialu albo temat
    chunkId: Mapped[uuid.UUID | None] = mapped_column(
        "chunk_id", ForeignKey("source_chunks.id", ondelete="SET NULL")
    )
    topic: Mapped[str] = mapped_column(String(300), default="")
    createdAt: Mapped[datetime] = mapped_column(
        "created_at", DateTime(timezone=True), server_default=func.now()
    )


# ocena sedziego AI: pytania z eksperymentu albo pytania kontrolnego
class JudgeEvaluation(Base):
    __tablename__ = "judge_evaluations"
    __table_args__ = (
        UniqueConstraint("generated_question_id", "judge_provider", "judge_model", "rubric_version"),
        UniqueConstraint("control_id", "judge_provider", "judge_model", "rubric_version"),
        CheckConstraint("num_nonnulls(generated_question_id, control_id) = 1", name="ck_judge_one_target"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    questionId: Mapped[uuid.UUID | None] = mapped_column(
        "generated_question_id", ForeignKey("generated_questions.id", ondelete="CASCADE"), index=True
    )
    controlId: Mapped[uuid.UUID | None] = mapped_column(
        "control_id", ForeignKey("control_questions.id", ondelete="CASCADE"), index=True
    )
    provider: Mapped[str] = mapped_column("judge_provider", String(16))
    model: Mapped[str] = mapped_column("judge_model", String(120))
    actualProvider: Mapped[str | None] = mapped_column("actual_provider", String(60))
    rubricVersion: Mapped[str] = mapped_column("rubric_version", String(20))
    promptHash: Mapped[str] = mapped_column("prompt_hash", String(64))
    scores: Mapped[dict] = mapped_column(JSONB)
    rationale: Mapped[str] = mapped_column(Text)
    rawText: Mapped[str] = mapped_column("raw_text", Text)
    tokensIn: Mapped[int] = mapped_column("tokens_in", Integer, default=0)
    tokensOut: Mapped[int] = mapped_column("tokens_out", Integer, default=0)
    costUsd: Mapped[float | None] = mapped_column("cost_usd", Float)
    durationMs: Mapped[int] = mapped_column("duration_ms", Integer, default=0)
    retries: Mapped[int] = mapped_column(Integer, default=0)
    createdAt: Mapped[datetime] = mapped_column(
        "created_at", DateTime(timezone=True), server_default=func.now()
    )


# slepa ocena czlowieka; round 2 = ta sama osoba po co najmniej dwoch tygodniach
class HumanRating(Base):
    __tablename__ = "human_ratings"
    __table_args__ = (UniqueConstraint("generated_question_id", "rater_id", "round"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    questionId: Mapped[uuid.UUID] = mapped_column(
        "generated_question_id", ForeignKey("generated_questions.id", ondelete="CASCADE"), index=True
    )
    raterId: Mapped[uuid.UUID] = mapped_column(
        "rater_id", ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    round: Mapped[int] = mapped_column(SmallInteger)
    scores: Mapped[dict] = mapped_column(JSONB)
    decision: Mapped[str] = mapped_column(String(8))  # accept / edit / reject
    durationMs: Mapped[int] = mapped_column("duration_ms", Integer)
    createdAt: Mapped[datetime] = mapped_column(
        "created_at", DateTime(timezone=True), server_default=func.now()
    )
