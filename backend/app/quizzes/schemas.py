import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.media.schemas import MediaOut
from app.modes.registry import BY_ID
from app.modes.schemas import ModeStatus

QType = Literal["single", "multi", "true_false", "open", "match"]
Scoring = Literal["all", "penalty", "perItem"]
Visibility = Literal["public", "unlisted", "friends", "private"]
Lang = Literal["pl", "en"]

MAX_OPTIONS = 10
MAX_ITEMS = 16  # elementy dopasowania
MAX_BUCKETS = 6


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@ Pytania @@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


class OptionIn(BaseModel):
    text: str = Field(min_length=1, max_length=200)
    isCorrect: bool = False
    bucket: int | None = Field(default=None, ge=0, lt=MAX_BUCKETS)  # tylko dopasowanie


class QuestionIn(BaseModel):
    type: QType
    text: str = Field(min_length=1, max_length=500)
    explanation: str = Field(default="", max_length=1000)
    difficulty: int = Field(default=2, ge=1, le=3)
    timeLimitS: int | None = Field(default=None, ge=5, le=300)
    points: int | None = Field(default=None, ge=0, le=10000)
    category: str | None = Field(default=None, max_length=50)
    mediaId: uuid.UUID | None = None
    options: list[OptionIn] = Field(default_factory=list, max_length=MAX_ITEMS)
    accepted: list[str] = Field(default_factory=list, max_length=20)
    fuzzyThreshold: int = Field(default=85, ge=50, le=100)
    caseSensitive: bool = False
    ignoreAccents: bool = True
    # dopasowanie: wiadra, sposob oceny, dopuszczalna liczba bledow, kara % za blad
    buckets: list[str] = Field(default_factory=list, max_length=MAX_BUCKETS)
    matchScoring: Scoring = "all"
    maxErrors: int = Field(default=0, ge=0, le=MAX_ITEMS)
    penalty: int = Field(default=25, ge=5, le=100)

    # zasady dla kazdego typu pytania
    @model_validator(mode="after")
    def checkType(self):
        opts = self.options
        good = sum(o.isCorrect for o in opts)
        if self.type == "open":
            self.accepted = [a.strip() for a in self.accepted if a.strip()]
            if opts:
                raise ValueError("pytanie otwarte nie ma opcji do wyboru")
            if not self.accepted:
                raise ValueError("pytanie otwarte wymaga co najmniej jednej akceptowanej odpowiedzi")
            if any(len(a) > 200 for a in self.accepted):
                raise ValueError("odpowiedz moze miec najwyzej 200 znakow")
            return self

        if self.accepted:
            raise ValueError("akceptowane odpowiedzi sa tylko dla pytan otwartych")
        texts = [o.text.strip().casefold() for o in opts]
        if len(set(texts)) != len(texts):
            raise ValueError("opcje odpowiedzi musza byc rozne")
        if self.type == "match":
            return self.checkMatch()
        if self.buckets or any(o.bucket is not None for o in opts):
            raise ValueError("wiadra sa tylko dla pytan z dopasowaniem")
        if len(opts) > MAX_OPTIONS:
            raise ValueError("pytanie wyboru wymaga od 2 do 10 opcji")
        if self.type == "true_false":
            if len(opts) != 2 or good != 1:
                raise ValueError("prawda/falsz: dokladnie 2 opcje i 1 poprawna")
        elif len(opts) < 2:
            raise ValueError("pytanie wyboru wymaga od 2 do 10 opcji")
        elif self.type == "single" and good != 1:
            raise ValueError("jednokrotny wybor: dokladnie 1 poprawna odpowiedz")
        elif self.type == "multi" and good < 1:
            raise ValueError("wielokrotny wybor: co najmniej 1 poprawna odpowiedz")
        return self

    # dopasowanie: 2-6 wiader, 2-16 elementow, element w wiadrze albo pulapka (None)
    def checkMatch(self):
        self.buckets = [b.strip() for b in self.buckets]
        if not 2 <= len(self.buckets) <= MAX_BUCKETS or not all(self.buckets):
            raise ValueError("dopasowanie wymaga od 2 do 6 wiader")
        if any(len(b) > 100 for b in self.buckets):
            raise ValueError("nazwa wiadra moze miec najwyzej 100 znakow")
        if len({b.casefold() for b in self.buckets}) != len(self.buckets):
            raise ValueError("wiadra musza miec rozne nazwy")
        opts = self.options
        if len(opts) < 2:
            raise ValueError("dopasowanie wymaga od 2 do 16 elementow")
        if any(o.bucket is not None and o.bucket >= len(self.buckets) for o in opts):
            raise ValueError("element w nieistniejacym wiadrze")
        if all(o.bucket is None for o in opts):
            raise ValueError("co najmniej jeden element musi nalezec do wiadra")
        if self.maxErrors >= len(opts):
            raise ValueError("dopuszczalna liczba bledow musi byc mniejsza niz liczba elementow")
        for o in opts:
            o.isCorrect = False
        return self


class OptionOut(BaseModel):
    id: uuid.UUID
    text: str
    isCorrect: bool
    bucket: int | None


class QuestionOut(BaseModel):
    id: uuid.UUID
    position: int
    type: QType
    text: str
    explanation: str
    difficulty: int
    timeLimitS: int | None
    points: int | None
    category: str | None
    origin: str
    sourceQuote: str | None
    media: MediaOut | None
    options: list[OptionOut]
    accepted: list[str]
    fuzzyThreshold: int
    caseSensitive: bool
    ignoreAccents: bool
    buckets: list[str]
    matchScoring: Scoring
    maxErrors: int
    penalty: int


# pytanie dla gracza (nie-wlasciciela): bez poprawnych odpowiedzi, wyjasnienia i cytatu
class PlayerOption(BaseModel):
    id: uuid.UUID
    text: str


class PlayerQuestionOut(BaseModel):
    id: uuid.UUID
    position: int
    type: QType
    text: str
    difficulty: int
    timeLimitS: int | None
    points: int | None
    category: str | None
    media: MediaOut | None
    options: list[PlayerOption]
    buckets: list[str]  # nazwy wiader (bez przypisan elementow)


class OrderIn(BaseModel):
    ids: list[uuid.UUID]


# odpowiedz gracza: wybrane opcje albo tekst (pytanie otwarte)
class CheckIn(BaseModel):
    odp: str = Field(default="", max_length=500)
    optionIds: list[uuid.UUID] = Field(default_factory=list, max_length=10)
    matches: dict[uuid.UUID, int] = Field(default_factory=dict, max_length=MAX_ITEMS)  # element -> wiadro


# wynik sprawdzenia: dopiero po odpowiedzi gracz dostaje poprawne odpowiedzi i wyjasnienie
class CheckOut(BaseModel):
    correct: bool
    fraction: float  # czesc punktow (dopasowanie: ocena czesciowa; reszta 0 albo 1)
    correctOptionIds: list[uuid.UUID]
    correctMatches: dict[uuid.UUID, int]  # dopasowanie: element -> wiadro (pulapek brak)
    accepted: list[str]
    explanation: str
    sourceQuote: str | None


# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$
# $$$$$$$$$$$$$$$$ Quizy $$$$$$$$$$$$$$$$$$
# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$


class QuizIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=1000)
    language: Lang = "pl"
    visibility: Visibility = "private"
    tags: list[str] = Field(default_factory=list, max_length=10)
    coverMediaId: uuid.UUID | None = None

    @model_validator(mode="after")
    def cleanTags(self):
        seen = []
        for t in self.tags:
            t = t.strip().lower()[:30]
            if t and t not in seen:
                seen.append(t)
        self.tags = seen
        return self


class QuizUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    language: Lang | None = None
    visibility: Visibility | None = None
    tags: list[str] | None = Field(default=None, max_length=10)
    coverMediaId: uuid.UUID | None = None
    disabledModes: list[str] | None = Field(default=None, max_length=20)

    @model_validator(mode="after")
    def knownModes(self):
        if self.disabledModes is not None:
            unknown = [m for m in self.disabledModes if m not in BY_ID]
            if unknown:
                raise ValueError("unknown_mode")
            self.disabledModes = sorted(set(self.disabledModes))
        return self


class QuizOut(BaseModel):
    id: uuid.UUID
    title: str
    description: str
    language: Lang
    visibility: Visibility
    tags: list[str]
    shareToken: str | None  # tylko dla wlasciciela
    cover: MediaOut | None
    isOwner: bool
    authorName: str
    questionCount: int
    isDraft: bool
    modes: list[ModeStatus]
    createdAt: datetime
    updatedAt: datetime


# wlasciciel dostaje pelne pytania (edytor), pozostali wersje gracza
class QuizDetail(QuizOut):
    questions: list[QuestionOut] | list[PlayerQuestionOut]
