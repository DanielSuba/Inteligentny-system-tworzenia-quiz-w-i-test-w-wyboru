import uuid
from datetime import datetime

from sqlalchemy import ARRAY, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, Uuid, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


# jedno generowanie: wszystko, co potrzebne do badan (model, strategia, prompt, koszty, czas)
class GenerationJob(Base):
    __tablename__ = "generation_jobs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    userId: Mapped[uuid.UUID] = mapped_column(
        "user_id", ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    # brak quizu: zadanie z eksperymentu (app/research)
    quizId: Mapped[uuid.UUID | None] = mapped_column(
        "quiz_id", ForeignKey("quizzes.id", ondelete="CASCADE"), index=True
    )
    sourceMode: Mapped[str] = mapped_column("source_mode", String(8))  # material / topic
    strategy: Mapped[str] = mapped_column(String(20))
    provider: Mapped[str] = mapped_column(String(16))
    model: Mapped[str] = mapped_column(String(120))
    actualProvider: Mapped[str | None] = mapped_column("actual_provider", String(60))
    keySource: Mapped[str] = mapped_column("key_source", String(8))  # user / system / local
    promptVersion: Mapped[str] = mapped_column("prompt_version", String(40))
    # skrot szablonow, przykladow i schematu (bez materialu)
    promptHash: Mapped[str | None] = mapped_column("prompt_hash", String(64))
    params: Mapped[dict] = mapped_column(JSONB)
    documentIds: Mapped[list[uuid.UUID]] = mapped_column("document_ids", ARRAY(Uuid), default=list)
    status: Mapped[str] = mapped_column(String(10), default="queued")  # queued/running/done/error
    progress: Mapped[int] = mapped_column(Integer, default=0)
    # pola sumaryczne: liczone z wierszy generation_calls
    calls: Mapped[int] = mapped_column(Integer, default=0)
    # porcje pytan utracone przez blad dostawcy (nie przez zla odpowiedz modelu): mozna je powtorzyc
    apiFailures: Mapped[int] = mapped_column("api_failures", Integer, default=0, server_default="0")
    tokensIn: Mapped[int] = mapped_column("tokens_in", Integer, default=0)
    tokensOut: Mapped[int] = mapped_column("tokens_out", Integer, default=0)
    costUsd: Mapped[float | None] = mapped_column("cost_usd", Float)
    durationMs: Mapped[int] = mapped_column("duration_ms", Integer, default=0)
    retries: Mapped[int] = mapped_column(Integer, default=0)
    # tokeny policzone szacunkowo (dostawca nie podal zuzycia w strumieniu)
    tokensEstimated: Mapped[bool] = mapped_column(
        "tokens_estimated", Boolean, default=False, server_default="false"
    )
    error: Mapped[str | None] = mapped_column(Text)
    createdAt: Mapped[datetime] = mapped_column(
        "created_at", DateTime(timezone=True), server_default=func.now()
    )
    finishedAt: Mapped[datetime | None] = mapped_column("finished_at", DateTime(timezone=True))
    # ostatni znak zycia dzialajacego zadania (wykrywanie zadan przerwanych awaria)
    heartbeatAt: Mapped[datetime | None] = mapped_column("heartbeat_at", DateTime(timezone=True))


# jedno wywolanie modelu, takze nieudane i awaryjne: surowa odpowiedz, tokeny, czas, skrot promptu
class GenerationCall(Base):
    __tablename__ = "generation_calls"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    jobId: Mapped[uuid.UUID] = mapped_column(
        "job_id", ForeignKey("generation_jobs.id", ondelete="CASCADE"), index=True
    )
    idx: Mapped[int] = mapped_column(Integer)  # kolejnosc w zadaniu
    chunkId: Mapped[uuid.UUID | None] = mapped_column(
        "chunk_id", ForeignKey("source_chunks.id", ondelete="SET NULL")
    )
    step: Mapped[str] = mapped_column(String(12))  # questions/concepts/critique/revise/regenerate
    round: Mapped[int] = mapped_column(Integer, default=0)  # runda krytyka (0 = pierwsze pytania)
    attempt: Mapped[int] = mapped_column(Integer)  # 1 = pierwsza proba w tym kroku
    kind: Mapped[str] = mapped_column(String(10))  # stream / fallback / plain
    provider: Mapped[str] = mapped_column(String(16))
    model: Mapped[str] = mapped_column(String(120))
    actualProvider: Mapped[str | None] = mapped_column("actual_provider", String(60))
    promptHash: Mapped[str] = mapped_column("prompt_hash", String(64), index=True)
    temperature: Mapped[float | None] = mapped_column(Float)  # brak: model jej nie przyjmuje
    # wczesniejsze pytania podane modelowi jako "nie powtarzaj"
    avoid: Mapped[list] = mapped_column(JSONB, default=list)
    rawText: Mapped[str] = mapped_column("raw_text", Text)
    status: Mapped[str] = mapped_column(String(12))  # ok / parse_error / api_error
    error: Mapped[str | None] = mapped_column(Text)
    tokensIn: Mapped[int] = mapped_column("tokens_in", Integer, default=0)
    tokensOut: Mapped[int] = mapped_column("tokens_out", Integer, default=0)
    tokensEstimated: Mapped[bool] = mapped_column("tokens_estimated", Boolean, default=False)
    costUsd: Mapped[float | None] = mapped_column("cost_usd", Float)
    durationMs: Mapped[int] = mapped_column("duration_ms", Integer, default=0)
    finishReason: Mapped[str | None] = mapped_column("finish_reason", String(30))
    createdAt: Mapped[datetime] = mapped_column(
        "created_at", DateTime(timezone=True), server_default=func.now()
    )


# pytanie zwrocone przez model, z wynikami automatycznych sprawdzen
class GeneratedQuestion(Base):
    __tablename__ = "generated_questions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    jobId: Mapped[uuid.UUID] = mapped_column(
        "job_id", ForeignKey("generation_jobs.id", ondelete="CASCADE"), index=True
    )
    idx: Mapped[int] = mapped_column(Integer)
    chunkId: Mapped[uuid.UUID | None] = mapped_column(
        "chunk_id", ForeignKey("source_chunks.id", ondelete="SET NULL")
    )
    # wywolanie, ktore zwrocilo to pytanie (surowa odpowiedz jest w generation_calls)
    callId: Mapped[uuid.UUID | None] = mapped_column(
        "call_id", ForeignKey("generation_calls.id", ondelete="SET NULL")
    )
    parsed: Mapped[dict] = mapped_column(JSONB)
    grounded: Mapped[bool | None] = mapped_column(Boolean)
    groundingScore: Mapped[float | None] = mapped_column("grounding_score", Float)
    duplicateOf: Mapped[str | None] = mapped_column("duplicate_of", String(500))
    validationErrors: Mapped[list] = mapped_column("validation_errors", JSONB, default=list)
    status: Mapped[str] = mapped_column(
        String(10), default="pending"
    )  # pending/accepted/edited/rejected/replaced
    createdAt: Mapped[datetime] = mapped_column(
        "created_at", DateTime(timezone=True), server_default=func.now()
    )


# decyzja recenzenta (dane do badan: ile pytan przyjeto bez zmian, jak duze byly poprawki)
class QuestionReview(Base):
    __tablename__ = "question_reviews"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    generatedQuestionId: Mapped[uuid.UUID] = mapped_column(
        "generated_question_id", ForeignKey("generated_questions.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[str] = mapped_column(String(10))  # accepted / edited / rejected
    final: Mapped[dict | None] = mapped_column(JSONB)
    editDistance: Mapped[int] = mapped_column("edit_distance", Integer, default=0)
    questionId: Mapped[uuid.UUID | None] = mapped_column(
        "question_id", ForeignKey("questions.id", ondelete="SET NULL")
    )
    reviewedAt: Mapped[datetime] = mapped_column(
        "reviewed_at", DateTime(timezone=True), server_default=func.now()
    )
