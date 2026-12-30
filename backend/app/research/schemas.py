import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.generation.outputs import QType
from app.generation.schemas import ModelRef, StrategyName
from app.quizzes.schemas import QuestionIn
from app.research.rubric import ErrorType, Rubric

MAX_JOBS = 400
MAX_QUESTIONS = 4000


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@ Eksperyment @@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


class SourceIn(BaseModel):
    kind: Literal["material", "topic"]
    documentId: uuid.UUID | None = None
    topic: str = Field(default="", max_length=300)
    language: Literal["pl", "en"] = "pl"

    @model_validator(mode="after")
    def checkSource(self):
        if self.kind == "material" and not self.documentId:
            raise ValueError("zrodlo z materialu wymaga materialu")
        if self.kind == "topic" and not self.topic.strip():
            raise ValueError("zrodlo z tematu wymaga tematu")
        return self


class ExperimentIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=1000)
    sources: list[SourceIn] = Field(min_length=1, max_length=10)
    models: list[ModelRef] = Field(min_length=1, max_length=12)
    strategies: list[StrategyName] = Field(min_length=1, max_length=4)
    count: int = Field(default=10, ge=1, le=50)  # pytan na jedno zadanie
    repetitions: int = Field(default=1, ge=1, le=5)
    types: list[QType] = Field(default_factory=lambda: ["single"], min_length=1)
    difficulty: int = Field(default=0, ge=0, le=3)
    temperature: float = Field(default=0.7, ge=0, le=1.5)
    critic: ModelRef | None = None
    rounds: int = Field(default=1, ge=1, le=2)

    @model_validator(mode="after")
    def checkSize(self):
        # powtorzone modele albo strategie liczylyby te same konfiguracje dwa razy
        if len({(m.provider, m.model) for m in self.models}) != len(self.models):
            raise ValueError("modele musza byc rozne")
        self.strategies = list(dict.fromkeys(self.strategies))
        self.types = list(dict.fromkeys(self.types))
        jobs = len(self.sources) * len(self.models) * len(self.strategies) * self.repetitions
        if jobs > MAX_JOBS or jobs * self.count > MAX_QUESTIONS:
            raise ValueError("eksperyment jest za duzy")
        return self


class ExperimentEstimate(BaseModel):
    jobs: int
    questions: int
    calls: int
    tokensIn: int
    tokensOut: int
    costUsd: float | None  # brak: nieznana cena co najmniej jednego modelu
    unknownPrices: list[str]


class ExperimentOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str
    status: Literal["ready", "running", "paused", "done"]
    activity: Literal["generate", "judge"]
    error: str | None
    jobs: int
    jobsDone: int
    jobsFailed: int  # do ponowienia: blad dostawcy albo przerwane
    questions: int
    createdAt: datetime


class SourceOut(BaseModel):
    key: str
    kind: Literal["material", "topic"]
    name: str
    language: str
    chunks: int


class RunOut(BaseModel):
    position: int
    model: str
    strategy: str
    sourceKey: str
    repetition: int
    status: str
    progress: int
    questions: int
    error: str | None


class JudgeProgress(BaseModel):
    provider: str
    model: str
    done: int
    controlsDone: int
    tested: bool  # sedzia jest tez testowanym modelem (ryzyko faworyzowania)


class ExperimentDetail(ExperimentOut):
    config: dict
    sources: list[SourceOut]
    runs: list[RunOut]
    judges: list[JudgeProgress]
    controls: int
    sample: int
    rated: int
    resample: int
    rerated: int


class JudgeStartIn(BaseModel):
    judges: list[ModelRef] = Field(min_length=1, max_length=2)


# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$
# $$$$$$$$$$$$ Pytania kontrolne $$$$$$$$$$$
# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$


class AutoControlsIn(BaseModel):
    count: int = Field(default=20, ge=3, le=30)


class ControlIn(BaseModel):
    sourceKey: str
    errorType: ErrorType
    note: str = Field(default="", max_length=300)
    question: QuestionIn


class ControlOut(BaseModel):
    id: uuid.UUID
    errorType: ErrorType
    note: str
    parsed: dict


# %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
# %%%%%%%%%%%%% Slepa ocena %%%%%%%%%%%%%%
# %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%


class SampleIn(BaseModel):
    size: int = Field(default=200, ge=1, le=1000)
    repeat: int = Field(default=30, ge=0, le=100)  # ile pytan wroci do ponownej oceny


# pytanie do oceny: bez modelu, strategii, zadania, numeru i wynikow automatycznych sprawdzen
class BlindQuestion(BaseModel):
    id: uuid.UUID
    type: str
    question: str
    options: list[dict]
    buckets: list[str]
    acceptedAnswers: list[str]
    explanation: str
    sourceQuote: str
    material: str | None
    topic: str | None
    hasDistractors: bool


class RatingState(BaseModel):
    round: int
    done: int
    total: int
    question: BlindQuestion | None
    nextAt: datetime | None  # kiedy bedzie mozna zrobic ponowna ocene


class RatingIn(Rubric):
    questionId: uuid.UUID
    decision: Literal["accept", "edit", "reject"]
    durationMs: int = Field(ge=0, le=3_600_000)


# &&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&
# &&&&&&&&&&&&&&&& Wyniki &&&&&&&&&&&&&&&&
# &&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&


class ResultRow(BaseModel):
    label: str
    model: str | None
    strategy: str | None
    questions: int
    firstTry: float | None  # odsetek poprawnych JSON-ow za pierwszym razem
    valid: float
    grounded: float | None
    duplicates: float
    judge: dict[str, float | None]
    judged: int
    human: dict[str, float | None]
    rated: int
    acceptUnchanged: float | None
    costUsd: float | None
    msPerQuestion: float | None


class Agreement(BaseModel):
    criterion: str
    n: int
    kappa: float | None


class JudgeQuality(BaseModel):
    judge: str
    detected: int
    controls: int
    byType: dict[str, list[int]]  # typ bledu -> [wykryte, wszystkie]
    agreement: list[Agreement]  # z pierwsza ocena czlowieka


class ResultsOut(BaseModel):
    byConfig: list[ResultRow]
    byMode: list[ResultRow]
    judges: list[JudgeQuality]
    selfAgreement: list[Agreement]  # pierwsza i ponowna ocena autora


class QuizFromIn(BaseModel):
    sourceKey: str
    count: int = Field(default=15, ge=5, le=50)
    title: str = Field(min_length=1, max_length=120)


class QuizFromOut(BaseModel):
    quizId: uuid.UUID
    questions: int
