from typing import Literal

from pydantic import BaseModel, Field

from app.media.schemas import MediaOut
from app.quizzes.schemas import QType

Phase = Literal["lobby", "question", "grading", "reveal", "leaderboard", "finished"]

# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@ Ustawienia @@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


class GameSettings(BaseModel):
    # shared_screen: rzutnik pokazuje pytanie, telefony sa pilotami; own_device: kazdy widzi pytanie u siebie
    display: Literal["shared_screen", "own_device"] = "shared_screen"
    timeLimitS: int = Field(default=20, ge=5, le=240)  # gdy pytanie nie ma wlasnego limitu
    basePoints: int = Field(default=1000, ge=100, le=2000)
    speedBonus: bool = True
    streakBonus: bool = True
    openGrading: Literal["auto", "host"] = "auto"
    maxPlayers: int = Field(default=16, ge=2, le=16)
    shuffleQuestions: bool = False
    shuffleOptions: bool = False
    leaderboardEach: bool = True
    hostPlays: bool = False
    pauseOnHostLeave: bool = True


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@ REST @@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


class GameIn(BaseModel):
    quizId: str
    mode: Literal["kahoot"] = "kahoot"
    settings: GameSettings = Field(default_factory=GameSettings)
    token: str | None = Field(default=None, max_length=32)  # quiz z linku udostepniania


class GameCreated(BaseModel):
    code: str
    hostToken: str | None  # token gracza-hosta (gdy host gra)


class GameInfo(BaseModel):
    code: str
    title: str
    phase: Phase
    players: int
    maxPlayers: int
    joinable: bool


class JoinIn(BaseModel):
    nickname: str = Field(default="", max_length=24)  # zalogowany: nazwa z profilu


class JoinOut(BaseModel):
    playerToken: str
    playerId: str


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@ Widoki gry @@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


# opcja w grze: lokalny klucz (o0, o1...), nie prawdziwe id; tekst tylko tam, gdzie widac pytanie
class ViewOption(BaseModel):
    key: str
    text: str | None


class ViewQuestion(BaseModel):
    key: str  # q0, q1... (prawdziwe id pytania nie trafia do klienta)
    index: int
    type: QType
    text: str | None
    media: MediaOut | None
    options: list[ViewOption]
    buckets: list[str]  # dopasowanie: nazwy wiader
    timeLimitS: int


class ViewPlayer(BaseModel):
    id: str
    nickname: str
    score: int
    connected: bool
    isHost: bool
    answered: bool


# ujawnienie: dopiero w fazie reveal (i pozniej)
class ViewReveal(BaseModel):
    correctKeys: list[str]
    accepted: list[str]
    explanation: str
    distribution: dict[str, int]
    correctCount: int
    answers: int
    correctMatches: dict[str, int]  # dopasowanie: klucz elementu -> wiadro


class ViewMe(BaseModel):
    id: str
    nickname: str
    score: int
    rank: int
    answered: bool
    lastCorrect: bool | None
    lastPoints: int
    streak: int


class LeaderRow(BaseModel):
    id: str
    nickname: str
    score: int
    delta: int


class GradingRow(BaseModel):
    playerId: str
    nickname: str
    odp: str
    correct: bool


# widok hosta: sterowanie; klucz odpowiedzi tylko gdy host nie gra
class ViewHost(BaseModel):
    answerKey: list[str] | None
    grading: list[GradingRow]
    pausedByHostLeave: bool


class GameView(BaseModel):
    code: str
    title: str
    mode: str
    phase: Phase
    display: Literal["shared_screen", "own_device"]
    index: int
    total: int
    question: ViewQuestion | None
    endsAt: int | None  # znacznik czasu serwera (ms) konca pytania
    serverNow: int
    paused: bool
    remainingMs: int | None
    answered: int
    players: list[ViewPlayer]
    me: ViewMe | None
    reveal: ViewReveal | None
    leaderboard: list[LeaderRow]
    host: ViewHost | None


# zdarzenia od klienta (kontrakt opisany w Info/realtime-events.md)
class AnswerEvent(BaseModel):
    questionKey: str
    optionKeys: list[str] = Field(default_factory=list, max_length=10)
    odp: str = Field(default="", max_length=500)
    matches: dict[str, int] = Field(
        default_factory=dict, max_length=16
    )  # dopasowanie: klucz elementu -> wiadro


class HostEvent(BaseModel):
    action: Literal[
        "start",
        "next",
        "pause",
        "resume",
        "skip",
        "addTime",
        "adjust",
        "kick",
        "end",
        "grade",
        "finishGrading",
    ]
    seconds: int | None = Field(default=None, ge=1, le=120)
    playerId: str | None = None
    delta: int | None = Field(default=None, ge=-100000, le=100000)
    correct: bool | None = None


class EventsSchema(BaseModel):
    view: GameView
    answer: AnswerEvent
    host: HostEvent
