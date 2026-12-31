import logging
from contextlib import asynccontextmanager

import socketio
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.ai.router import router as aiRouter
from app.apikeys.router import router as keysRouter
from app.auth.router import router as authRouter
from app.common.csrf import csrfMiddleware
from app.common.health import router as healthRouter
from app.common.safety import installLogFilter, validationHandler
from app.common.storage import URL_PREFIX, getStorage
from app.config import getSettings
from app.db.session import makeSession
from app.external.router import router as externalRouter
from app.game.jeopardy.router import router as jeopardyRouter
from app.game.lifecycle import startGames, stopGames
from app.game.router import router as gamesRouter
from app.game.sockets import sio
from app.generation.router import router as generationRouter
from app.generation.stale import interruptAll
from app.generation.tasks import broker
from app.learn.router import router as learnRouter
from app.linktest.router import router as testsRouter
from app.media.router import router as mediaRouter
from app.modes.router import router as modesRouter
from app.profile.router import router as meRouter
from app.quizzes.drafts import cleanup as draftCleanup
from app.quizzes.router import router as quizRouter
from app.research.router import router as researchRouter
from app.research.stale import pauseAll
from app.sources.router import router as sourcesRouter
from app.twofactor.router import router as twofactorRouter

settings = getSettings()
log = logging.getLogger("apocrypha")


# start i stop kolejki zadan razem z API
@asynccontextmanager
async def lifespan(_app: FastAPI):
    # kolejka w pamieci: zadania sprzed restartu juz sie nie wykonaja
    # brak bazy nie blokuje startu API (strona /status pokaze, co nie dziala)
    if settings.taskBroker == "memory" and settings.appEnv != "test":
        try:
            async with makeSession() as db:
                await interruptAll(db)
                await pauseAll(db)
        except Exception as e:
            log.warning("nie udalo sie oznaczyc przerwanych zadan: %s", e)
    await broker.startup()
    try:
        async with makeSession() as db:
            await draftCleanup(db)
    except Exception as e:
        log.warning("nie udalo sie usunac pustych szkicow: %s", e)
    games = await startGames()
    yield
    await stopGames(games)
    await broker.shutdown()


app = FastAPI(title="Apocrypha API", version="0.1.0", lifespan=lifespan)

app.middleware("http")(csrfMiddleware)
app.add_exception_handler(RequestValidationError, validationHandler)
installLogFilter()

# frontend w trybie dev chodzi przez proxy Vite, CORS jest na wypadek bezposrednich zapytan
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontendUrl],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(healthRouter, prefix="/api")
app.include_router(authRouter, prefix="/api")
app.include_router(meRouter, prefix="/api")
app.include_router(quizRouter, prefix="/api")
app.include_router(mediaRouter, prefix="/api")
app.include_router(twofactorRouter, prefix="/api")
app.include_router(keysRouter, prefix="/api")
app.include_router(aiRouter, prefix="/api")
app.include_router(sourcesRouter, prefix="/api")
app.include_router(generationRouter, prefix="/api")
app.include_router(externalRouter, prefix="/api")
app.include_router(learnRouter, prefix="/api")
app.include_router(modesRouter, prefix="/api")
app.include_router(testsRouter, prefix="/api")
app.include_router(gamesRouter, prefix="/api")
app.include_router(jeopardyRouter, prefix="/api")
app.include_router(researchRouter, prefix="/api")

# gra w czasie rzeczywistym: socket.io pod /ws/socket.io
app.mount("/ws", socketio.ASGIApp(sio, socketio_path="ws/socket.io"))

# pliki uzytkownikow (avatary)
app.mount(URL_PREFIX.rstrip("/"), StaticFiles(directory=getStorage().root), name="media")
