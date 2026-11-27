import asyncio
import contextlib
import logging

from app.db.redis import redis
from app.game.manager import manager

log = logging.getLogger("apocrypha")
CLEANUP_S = 10


# start API: gry ze snapshotow w Redisie wracaja do pamieci, potem petla sprzatania
async def startGames() -> asyncio.Task:
    manager.redis = redis
    try:
        n = await manager.restore()
        if n:
            log.info("przywrocone gry: %s", n)
    except Exception as e:
        log.warning("przywracanie gier: %s", e)

    async def loop():
        while True:
            await asyncio.sleep(CLEANUP_S)
            try:
                await manager.cleanup()
            except Exception as e:
                log.warning("sprzatanie gier: %s", e)

    return asyncio.create_task(loop())


async def stopGames(task: asyncio.Task) -> None:
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task
    for e in list(manager.games.values()):
        await e.close()
