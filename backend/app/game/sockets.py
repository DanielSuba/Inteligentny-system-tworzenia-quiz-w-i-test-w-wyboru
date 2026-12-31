import logging
from http.cookies import SimpleCookie

import socketio
from pydantic import ValidationError

from app.auth.sessions import COOKIE, getSessionUser
from app.config import getSettings
from app.db.redis import redis
from app.game.engine import GameError
from app.game.jeopardy.views import jeopardyView
from app.game.manager import manager
from app.game.state import GameState, nowMs
from app.game.views import gameView

log = logging.getLogger("apocrypha")

# serwer socket.io obok FastAPI; pokoj = kod gry
sio = socketio.AsyncServer(
    async_mode="asgi", cors_allowed_origins=[getSettings().frontendUrl], ping_interval=10, ping_timeout=10
)
# polaczenia hosta (ekran/panel; moze byc kilka kart): kod gry -> sid-y
hostSids: dict[str, set[str]] = {}
# "widok ekranu" (telewizor): tylko do ogladania, bez tajnych danych
screenSids: dict[str, set[str]] = {}


def cookieUser(environ: dict) -> str | None:
    jar = SimpleCookie(environ.get("HTTP_COOKIE", ""))
    return jar[COOKIE].value if COOKIE in jar else None


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@ Wysylka @@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


# widok wedlug trybu gry
def viewFor(game: GameState, playerId: str | None = None, isHost: bool = False) -> dict:
    if game.mode == "jeopardy":
        engine = manager.games.get(game.code)
        ready = isHost and game.phase == "question" and engine is not None and engine.ready()
        view = jeopardyView(game, playerId, isHost, ready)
    else:
        view = gameView(game, playerId, isHost)
    return view.model_dump(mode="json")


# kazdy odbiorca dostaje wlasny widok (host: sterowanie; gracz: tylko to, co mu wolno)
async def broadcast(game: GameState) -> None:
    hostPlayer = next((p for p in game.players.values() if p.isHost and not p.kicked), None)
    for sid in list(hostSids.get(game.code, ())):
        await sio.emit("state", viewFor(game, hostPlayer.id if hostPlayer else None, True), to=sid)
    for sid in list(screenSids.get(game.code, ())):
        await sio.emit("state", viewFor(game), to=sid)
    for p in game.players.values():
        if p.sid and p.connected and not p.kicked and not p.isHost:
            await sio.emit("state", viewFor(game, p.id), to=p.sid)


async def onKick(game: GameState, playerId: str) -> None:
    p = game.players.get(playerId)
    if p and p.sid:
        await sio.emit("kicked", {}, to=p.sid)
        await sio.disconnect(p.sid)


manager.broadcast = broadcast
manager.onKick = onKick


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@ Polaczenia @@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


# gracz: auth = {code, token}; host: {code, host: true} + ciasteczko sesji; ekran: {code, screen: true}
@sio.event
async def connect(sid, environ, auth):
    auth = auth or {}
    code = str(auth.get("code", ""))
    try:
        e = manager.get(code)
    except GameError:
        raise socketio.exceptions.ConnectionRefusedError("game_not_found") from None
    g = e.state
    if auth.get("host"):
        cookie = cookieUser(environ)
        userId = await getSessionUser(redis, cookie) if cookie else None
        if userId != g.hostId:
            raise socketio.exceptions.ConnectionRefusedError("not_host")
        await sio.save_session(sid, {"code": code, "host": True})
        hostSids.setdefault(code, set()).add(sid)
        g.hostConnected = True
        hostPlayer = next((p for p in g.players.values() if p.isHost), None)
        if hostPlayer:
            hostPlayer.connected, hostPlayer.lastSeen = True, nowMs()
    elif auth.get("screen"):
        if g.mode != "jeopardy":
            raise socketio.exceptions.ConnectionRefusedError("no_screen")
        await sio.save_session(sid, {"code": code, "screen": True})
        screenSids.setdefault(code, set()).add(sid)
        await sio.emit("state", viewFor(g), to=sid)
        return
    else:
        try:
            p = manager.byToken(code, str(auth.get("token", "")))
        except GameError:
            raise socketio.exceptions.ConnectionRefusedError("player_not_found") from None
        # nowe polaczenie tego samego gracza zastepuje stare (np. druga karta)
        if p.sid and p.sid != sid:
            await sio.disconnect(p.sid)
        p.sid, p.connected, p.lastSeen = sid, True, nowMs()
        await sio.save_session(sid, {"code": code, "playerId": p.id})
    await sio.enter_room(sid, code)
    await e.changed(snapshot=False)


@sio.event
async def disconnect(sid, reason=None):
    s = await sio.get_session(sid)
    code = s.get("code")
    e = manager.games.get(code or "")
    if not e:
        return
    g = e.state
    if s.get("screen"):
        screenSids.get(code, set()).discard(sid)
        return
    async with e.lock:
        if s.get("host"):
            hostSids.get(code, set()).discard(sid)
            if not hostSids.get(code):
                g.hostConnected = False
                e.hostLeft()
        else:
            p = g.players.get(s.get("playerId", ""))
            if p and p.sid == sid:
                p.connected, p.sid, p.lastSeen = False, None, nowMs()
        await e.changed(snapshot=False)


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@ Zdarzenia @@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


# zegar serwera: klient liczy przesuniecie (czas wyslania i odbioru) i pokazuje dokladny licznik
@sio.event
async def time(sid, data=None):
    return {"serverNow": nowMs()}


@sio.event
async def answer(sid, data):
    s = await sio.get_session(sid)
    try:
        e = manager.get(s.get("code", ""))
        ev = e.answerModel(**(data or {}))
        playerId = s.get("playerId")
        if s.get("host"):
            hostPlayer = next((p for p in e.state.players.values() if p.isHost), None)
            playerId = hostPlayer.id if hostPlayer else None
        async with e.lock:
            await e.answer(playerId or "", ev)
        return {"ok": True}
    except GameError as ex:
        return {"ok": False, "error": ex.code}
    except ValidationError:
        return {"ok": False, "error": "validation_error"}


@sio.event
async def host(sid, data):
    s = await sio.get_session(sid)
    if not s.get("host"):
        return {"ok": False, "error": "not_host"}
    try:
        e = manager.get(s["code"])
        ev = e.hostModel(**(data or {}))
        async with e.lock:
            await e.host(ev)
        return {"ok": True}
    except GameError as ex:
        return {"ok": False, "error": ex.code}
    except ValidationError:
        return {"ok": False, "error": "validation_error"}
