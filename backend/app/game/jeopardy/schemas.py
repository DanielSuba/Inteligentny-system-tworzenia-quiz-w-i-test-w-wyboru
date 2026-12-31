from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.game.schemas import AnswerEvent, ViewQuestion, ViewReveal
from app.quizzes.schemas import QType

JeopardyPhase = Literal["lobby", "board", "question", "judging", "reveal", "finished"]

MIN_CATS, MAX_CATS, MAX_TILES = 2, 6, 10

# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$
# $$$$$$$$$$$$$$ Ustawienia $$$$$$$$$$$$$$
# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$


class JeopardySettings(BaseModel):
    display: Literal["shared_screen", "own_device"] = "shared_screen"
    # kto z reszty dostaje punkty po bledzie glownego: pierwszy w kole albo najszybszy
    stealOrder: Literal["order", "fastest"] = "order"
    penaltyPct: Literal[0, 50, 100] = 100
    autoScore: bool = False  # False: punkty zatwierdza host
    # pass: przycisk "Nie odpowiadam"; optIn: najpierw "Odpowiadam", potem odpowiedz
    answerMode: Literal["pass", "optIn"] = "pass"
    timerOn: bool = True
    timerS: int = Field(default=60, ge=5, le=600)  # tylko dekoracja, niczego nie blokuje
    maxPlayers: int = Field(default=16, ge=2, le=16)
    hostPlays: bool = False


# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$
# $$$$$$$$$$$$$$$ Plansza $$$$$$$$$$$$$$$$
# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$


class BoardTile(BaseModel):
    questionId: str
    value: int = Field(ge=10, le=10000)


class BoardCategory(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    tiles: list[BoardTile] = Field(min_length=1, max_length=MAX_TILES)

    @field_validator("name", mode="before")
    @classmethod
    def trim(cls, v):
        return v.strip() if isinstance(v, str) else v


class Board(BaseModel):
    categories: list[BoardCategory] = Field(min_length=MIN_CATS, max_length=MAX_CATS)

    @field_validator("categories")
    @classmethod
    def unique(cls, v):
        ids = [t.questionId for c in v for t in c.tiles]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate_question")
        return v


class BoardQuestion(BaseModel):
    id: str
    quizId: str
    type: QType
    text: str
    difficulty: int


# propozycja planszy; luzniejsza niz Board (maly quiz moze nie miec dwoch kategorii)
class DraftCategory(BaseModel):
    name: str
    tiles: list[BoardTile]


# temat do wyboru: kategoria pytan z quizu albo caly quiz bez kategorii
class BoardTopic(BaseModel):
    id: str
    quizId: str
    quizTitle: str
    name: str
    questionIds: list[str]
    categories: list[DraftCategory]  # trafia na plansze po zaznaczeniu, po 10 pytan


class BoardDraft(BaseModel):
    categories: list[DraftCategory]
    topics: list[BoardTopic]
    questions: list[BoardQuestion]
    saved: bool  # uklad zapisany wczesniej przez autora
    canSave: bool  # autor quizu: uklad zapisze sie przy tworzeniu gry


class JeopardyIn(BaseModel):
    quizId: str
    token: str | None = Field(default=None, max_length=32)
    settings: JeopardySettings = Field(default_factory=JeopardySettings)
    board: Board


# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$
# $$$$$$$$$$$$$$ Widoki gry $$$$$$$$$$$$$$
# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$

# co gracz zrobil w biezacym pytaniu (tresc odpowiedzi jest tajna do wyniku)
Move = Literal["none", "declared", "answered", "passed", "skipped"]


class ViewTile(BaseModel):
    key: str
    value: int
    done: bool


class ViewCategory(BaseModel):
    name: str
    tiles: list[ViewTile]


class ViewSeat(BaseModel):
    id: str
    nickname: str
    score: int
    rank: int
    connected: bool
    isHost: bool
    move: Move


class ViewResult(BaseModel):
    playerId: str
    nickname: str
    isMain: bool
    odp: str  # opis odpowiedzi; pusty = brak
    correct: bool | None  # None: nie bylo odpowiedzi
    points: int


class JeopardyMe(BaseModel):
    id: str
    move: Move
    answer: AnswerEvent | None  # wlasna odpowiedz (do poprawienia przed zamknieciem)


class JeopardyHost(BaseModel):
    ready: bool  # glowny i wszyscy zgloszeni juz zdecydowali: mozna zamknac odpowiadanie
    rows: list[ViewResult]  # ocena: propozycja punktow
    minus: int  # ile odejmuje przycisk kary


class JeopardyView(BaseModel):
    code: str
    title: str
    mode: Literal["jeopardy"]
    phase: JeopardyPhase
    serverNow: int
    settings: JeopardySettings
    categories: list[ViewCategory]
    tilesLeft: int
    players: list[ViewSeat]  # w kolejnosci wybierania
    turnId: str | None
    mainId: str | None
    question: ViewQuestion | None
    category: str | None
    value: int
    # zasada biezacego pytania (zmiana ustawien dziala dopiero od nastepnego)
    answerMode: Literal["pass", "optIn"]
    timerEndsAt: int | None
    timerLeftMs: int | None  # zatrzymany licznik
    timerS: int  # 0 = bez licznika
    cancelled: bool
    reveal: ViewReveal | None
    results: list[ViewResult]
    me: JeopardyMe | None
    host: JeopardyHost | None


# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$
# $$$$$$$$$$$$$$ Zdarzenia $$$$$$$$$$$$$$$
# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$


# ruch gracza (zdarzenie "answer"): wybor pola, odpowiedz, rezygnacja, zgloszenie
class JeopardyMove(AnswerEvent):
    action: Literal["pick", "answer", "pass", "optIn"]


class JeopardyCommand(BaseModel):
    action: Literal[
        "start",
        "pick",
        "skipPlayer",
        "setTurn",
        "order",
        "shuffleOrder",
        "close",
        "judge",
        "award",
        "confirm",
        "reopen",
        "cancel",
        "returnTile",
        "next",
        "timerStart",
        "timerStop",
        "timerRestart",
        "settings",
        "adjust",
        "kick",
        "end",
    ]
    questionKey: str | None = None
    playerId: str | None = None
    playerIds: list[str] | None = Field(default=None, max_length=40)
    correct: bool | None = None
    award: Literal["plus", "zero", "minus"] | None = None
    delta: int | None = Field(default=None, ge=-100000, le=100000)
    settings: JeopardySettings | None = None
