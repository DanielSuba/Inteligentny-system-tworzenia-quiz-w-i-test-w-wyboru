import math
import uuid
from datetime import UTC, datetime

from fastapi import HTTPException
from redis.asyncio import Redis

from app.ai.registry import registry
from app.config import getSettings
from app.generation.runner import PER_CALL_MATERIAL, PER_CALL_TOPIC
from app.generation.schemas import JobIn

DAY_SECONDS = 86400


# klucz systemowy (koszt wlasciciela serwera): tylko modele z rejestru models.yaml
def checkSystemModel(provider: str, model: str) -> None:
    if not any(m["provider"] == provider and m["id"] == model for m in registry()):
        raise HTTPException(400, "model_not_allowed")


# ile wywolan modelu zrobi zadanie (tyle zuzyje z limitu dziennego)
def plannedCalls(data: JobIn) -> int:
    per = PER_CALL_MATERIAL if data.mode == "material" else PER_CALL_TOPIC
    return math.ceil(data.count / per)


# zuzywa n wywolan z dziennego limitu (dzien w UTC); po przekroczeniu cofa i odrzuca (429)
async def useDaily(redis: Redis, userId: uuid.UUID, n: int) -> None:
    key = f"daily:{userId}:{datetime.now(UTC).date()}"
    async with redis.pipeline(transaction=True) as pipe:
        pipe.incrby(key, n)
        # waznosc ustawiana przy pierwszym zwiekszeniu (NX), zeby licznik nie zostal bez konca
        pipe.expire(key, 2 * DAY_SECONDS, nx=True)
        used, _ = await pipe.execute()
    if used > getSettings().systemDailyCalls:
        await redis.decrby(key, n)
        raise HTTPException(429, "daily_limit")
