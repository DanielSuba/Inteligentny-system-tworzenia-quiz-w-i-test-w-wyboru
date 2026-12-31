import json
import logging
import random
import secrets
import uuid

from redis.asyncio import Redis

from app.auth.security import hashToken
from app.game import store
from app.game.engine import Engine, GameError, Hooks
from app.game.jeopardy.engine import JeopardyEngine
from app.game.jeopardy.schemas import JeopardySettings
from app.game.modes.kahoot import KahootMode
from app.game.schemas import GameSettings
from app.game.state import GameState, PlayerState, nowMs

log = logging.getLogger("apocrypha")

SNAP = "game:"  # game:<kod> -> snapshot stanu (JSON)
IDLE_MS = 2 * 3600 * 1000  # gra bez ruchu dluzej niz 2 h wygasa
LOBBY_GRACE_MS = 60 * 1000  # rozlaczony gracz w lobby znika po 60 s


# silnik dla trybu gry: Jeopardy ma wlasny przebieg, Kahoot wspolny silnik z zasadami trybu
def makeEngine(state: GameState, hooks: Hooks) -> Engine:
    if state.mode == "jeopardy":
        return JeopardyEngine(state, hooks)
    return Engine(state, KahootMode(), hooks)


# zdarzenia silnika -> zapis do bazy, snapshot w Redisie, wysylka (broadcast ustawia modul socketow)
class ManagerHooks(Hooks):
    def __init__(self, manager: "GameManager"):
        self.m = manager

    async def notify(self, game):
        await self.m.broadcast(game)

    async def snapshot(self, game):
        await self.m.saveSnapshot(game)

    async def started(self, game):
        await store.saveStatus(game, "playing")

    async def saveAnswers(self, game):
        await store.saveAnswers(game)

    async def saveEnd(self, game):
        await store.saveEnd(game)

    async def kicked(self, game, playerId):
        await self.m.onKick(game, playerId)


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@ Menedzer @@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


# wszystkie aktywne gry w pamieci procesu (backend gry = jeden worker uvicorna)
class GameManager:
    def __init__(self):
        self.games: dict[str, Engine] = {}
        self.redis: Redis | None = None
        self.hooks = ManagerHooks(self)

    # podmieniane przez modul socketow (wysylka widokow do pokoju)
    async def broadcast(self, game: GameState) -> None: ...

    async def onKick(self, game: GameState, playerId: str) -> None: ...

    def get(self, code: str) -> Engine:
        e = self.games.get(code)
        if not e:
            raise GameError("game_not_found")
        return e

    # kod 6-cyfrowy unikalny wsrod aktywnych gier
    def newCode(self) -> str:
        while True:
            code = f"{random.SystemRandom().randrange(1_000_000):06d}"
            if code not in self.games:
                return code

    async def create(
        self,
        hostId: str,
        quizId: str | None,
        title: str,
        mode: str,
        settings: GameSettings | JeopardySettings,
        questions: list,
    ) -> Engine:
        state = GameState(
            id=str(uuid.uuid4()),
            code=self.newCode(),
            quizId=quizId,
            hostId=hostId,
            title=title,
            mode=mode,
            settings=settings.model_dump(),
            questions=questions,
        )
        await store.saveSession(state)
        engine = makeEngine(state, self.hooks)
        self.games[state.code] = engine
        await self.saveSnapshot(state)
        return engine

    # nowy gracz (gosc z nickiem albo zalogowany); zwraca surowy token gracza
    async def join(
        self, code: str, nickname: str, userId: str | None = None, isHost: bool = False
    ) -> tuple[PlayerState, str]:
        e = self.get(code)
        g = e.state
        async with e.lock:
            nick = nickname.strip()
            if g.phase == "finished" or (g.phase != "lobby" and not e.joinLate and not isHost):
                raise GameError("game_started")
            if not 2 <= len(nick) <= 24:
                raise GameError("invalid_nickname")
            active = [p for p in g.players.values() if not p.kicked]
            if any(p.nickname.lower() == nick.lower() for p in active):
                raise GameError("nickname_taken")
            if len([p for p in active if not p.isHost]) >= g.cfg.maxPlayers and not isHost:
                raise GameError("game_full")
            raw = secrets.token_urlsafe(24)
            p = PlayerState(
                id=str(uuid.uuid4()), nickname=nick, tokenHash=hashToken(raw), userId=userId, isHost=isHost
            )
            p.lastSeen = nowMs()
            g.players[p.id] = p
            await store.savePlayer(g, p)
            await e.changed()
        return p, raw

    def byToken(self, code: str, token: str) -> PlayerState:
        g = self.get(code).state
        h = hashToken(token or "")
        for p in g.players.values():
            if p.tokenHash == h and not p.kicked:
                return p
        raise GameError("player_not_found")

    # @@@@@@@@@@@@@@ Snapshot i wznowienie @@@@@@@@@@@@@@

    async def saveSnapshot(self, game: GameState) -> None:
        if not self.redis:
            return
        try:
            await self.redis.set(SNAP + game.code, json.dumps(game.toDict()), ex=IDLE_MS // 1000)
            if game.phase == "finished":
                await self.redis.expire(SNAP + game.code, 600)
        except Exception as ex:
            log.warning("snapshot gry %s: %s", game.code, ex)

    # po restarcie backendu: gry z Redisa wracaja do pamieci (gracze laczą sie ponownie tokenem)
    async def restore(self) -> int:
        if not self.redis:
            return 0
        n = 0
        async for key in self.redis.scan_iter(match=SNAP + "*"):
            raw = await self.redis.get(key)
            if not raw:
                continue
            state = GameState.fromDict(json.loads(raw))
            if state.phase == "finished" or state.code in self.games:
                continue
            engine = makeEngine(state, self.hooks)
            self.games[state.code] = engine
            async with engine.lock:
                await engine.restore()
            n += 1
        return n

    # sprzatanie: gry bez ruchu > 2 h, zakonczone, rozlaczeni gracze w lobby po 60 s
    async def cleanup(self) -> None:
        now = nowMs()
        for code, e in list(self.games.items()):
            g = e.state
            if now - g.lastActivity > IDLE_MS or (g.phase == "finished" and now - g.lastActivity > 600_000):
                await e.close()
                self.games.pop(code, None)
                continue
            if g.phase == "lobby":
                gone = [
                    p.id
                    for p in g.players.values()
                    if not p.connected and not p.kicked and not p.isHost and now - p.lastSeen > LOBBY_GRACE_MS
                ]
                for pid in gone:
                    g.players[pid].kicked = True
                if gone:
                    await e.changed()


manager = GameManager()
