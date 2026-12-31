import time
from dataclasses import asdict, dataclass, field

from app.game.jeopardy.schemas import JeopardySettings
from app.game.jeopardy.state import JeopardyState
from app.game.schemas import GameSettings


def nowMs() -> int:
    return int(time.time() * 1000)


# gracz w pamieci gry (sid = biezace polaczenie socket, nie trafia do snapshotu)
@dataclass
class PlayerState:
    id: str
    nickname: str
    tokenHash: str
    userId: str | None = None
    isHost: bool = False
    score: int = 0
    streak: int = 0
    connected: bool = False
    kicked: bool = False
    lastSeen: int = 0
    sid: str | None = None


# odpowiedz na jedno pytanie
@dataclass
class AnswerState:
    playerId: str
    optionKeys: list[str] = field(default_factory=list)
    odp: str = ""
    matches: dict[str, int] = field(default_factory=dict)  # dopasowanie: klucz elementu -> wiadro
    correct: bool = False
    fraction: float = 0.0  # czesc punktow (dopasowanie z ocena czesciowa)
    points: int = 0
    ms: int = 0
    gradedBy: str = "auto"


# caly stan gry; to_dict/from_dict = snapshot w Redisie (wznowienie po restarcie)
@dataclass
class GameState:
    id: str
    code: str
    quizId: str | None
    hostId: str
    title: str
    mode: str
    settings: dict
    questions: list[dict]
    phase: str = "lobby"
    index: int = -1
    startedAtMs: int | None = None  # poczatek biezacego pytania
    endsAt: int | None = None
    paused: bool = False
    remainingMs: int | None = None
    pausedByHostLeave: bool = False
    hostConnected: bool = False
    players: dict[str, PlayerState] = field(default_factory=dict)
    answers: dict[str, dict[str, AnswerState]] = field(default_factory=dict)  # indeks pytania -> gracz -> odp
    lastScores: dict[str, int] = field(default_factory=dict)  # wyniki sprzed pytania (zmiana w rankingu)
    skipped: list[int] = field(default_factory=list)
    jeopardy: JeopardyState | None = None
    lastActivity: int = field(default_factory=nowMs)

    @property
    def cfg(self) -> GameSettings | JeopardySettings:
        return (JeopardySettings if self.mode == "jeopardy" else GameSettings)(**self.settings)

    @property
    def question(self) -> dict | None:
        return self.questions[self.index] if 0 <= self.index < len(self.questions) else None

    def current(self) -> dict[str, AnswerState]:
        return self.answers.setdefault(str(self.index), {})

    # gracze, od ktorych czekamy na odpowiedz (host tylko gdy gra)
    def answering(self) -> list[PlayerState]:
        return [p for p in self.players.values() if not p.kicked and (not p.isHost or self.cfg.hostPlays)]

    def toDict(self) -> dict:
        d = asdict(self)
        for p in d["players"].values():
            p["sid"] = None
            p["connected"] = False
        d["hostConnected"] = False
        return d

    @staticmethod
    def fromDict(d: dict) -> "GameState":
        g = GameState(**{k: v for k, v in d.items() if k not in ("players", "answers")})
        g.players = {k: PlayerState(**v) for k, v in d.get("players", {}).items()}
        g.answers = {i: {k: AnswerState(**a) for k, a in m.items()} for i, m in d.get("answers", {}).items()}
        if d.get("jeopardy"):
            g.jeopardy = JeopardyState(**d["jeopardy"])
        return g
