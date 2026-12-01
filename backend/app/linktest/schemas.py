import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.media.schemas import MediaOut
from app.quizzes.schemas import QType

# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@ Autor @@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


class TestIn(BaseModel):
    title: str = Field(default="", max_length=120)  # puste = tytul quizu
    showAnswers: bool = False


class TestUpdate(BaseModel):
    status: Literal["open", "closed"] | None = None
    showAnswers: bool | None = None


class TestOut(BaseModel):
    id: uuid.UUID
    quizId: uuid.UUID
    token: str
    title: str
    showAnswers: bool
    status: Literal["open", "closed"]
    questionCount: int
    started: int
    finished: int
    createdAt: datetime
    closedAt: datetime | None


# statystyki pytania: trudnosc p, dyskryminacja D (od 30 pelnych podejsc), wybor opcji, czas
class OptionStat(BaseModel):
    id: uuid.UUID
    text: str
    isCorrect: bool
    chosen: int


class ItemStat(BaseModel):
    questionId: uuid.UUID
    position: int
    type: QType
    text: str
    answered: int
    p: float | None
    d: float | None
    meanMs: int | None
    options: list[OptionStat]


class AnalysisOut(BaseModel):
    testId: uuid.UUID
    quizId: uuid.UUID
    title: str
    status: Literal["open", "closed"]
    started: int
    finished: int
    minForD: int
    items: list[ItemStat]


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@ Uczestnik @@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


class TestInfo(BaseModel):
    title: str
    questionCount: int
    open: bool


class TestStartIn(BaseModel):
    nickname: str = Field(min_length=2, max_length=24)
    consent: Literal[True]


class TestOption(BaseModel):
    id: uuid.UUID
    text: str


# pytanie dla uczestnika: bez poprawnych odpowiedzi
class TestQuestion(BaseModel):
    id: uuid.UUID
    type: QType
    text: str
    media: MediaOut | None
    options: list[TestOption]
    buckets: list[str]  # dopasowanie: nazwy wiader


class ReviewItem(BaseModel):
    text: str
    correct: bool
    correctAnswers: list[str]
    yourAnswer: list[str]


class TestResult(BaseModel):
    score: int
    maxScore: int
    pct: int
    review: list[ReviewItem] | None  # tylko gdy autor wlaczyl pokazywanie odpowiedzi


class AttemptState(BaseModel):
    nickname: str
    position: int
    total: int
    question: TestQuestion | None
    result: TestResult | None


class StartOut(AttemptState):
    attemptToken: str  # zapisywany w przegladarce; wraca w naglowku X-Attempt-Token


class TestAnswerIn(BaseModel):
    questionId: uuid.UUID
    optionIds: list[uuid.UUID] = Field(default_factory=list, max_length=10)
    odp: str = Field(default="", max_length=500)
    matches: dict[uuid.UUID, int] = Field(
        default_factory=dict, max_length=16
    )  # dopasowanie: element -> wiadro
