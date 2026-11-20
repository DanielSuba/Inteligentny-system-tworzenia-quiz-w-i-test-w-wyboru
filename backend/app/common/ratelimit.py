from fastapi import Depends, HTTPException, Request
from redis.asyncio import Redis

from app.auth.sessions import COOKIE, getSessionUser
from app.config import getSettings
from app.db.redis import getRedis


# adres klienta; za zaufanym proxy (TRUST_PROXY) ostatni wpis X-Forwarded-For,
# bo dopisuje go nasze proxy, a wczesniejsze wpisy klient moze podrobic
def clientIp(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if getSettings().trustProxy and forwarded.strip():
        return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


# jedno trafienie w licznik; po przekroczeniu 429
async def hit(redis: Redis, key: str, limit: int, windowS: int) -> None:
    n = await redis.incr(key)
    if n == 1:
        await redis.expire(key, windowS)
    if n > limit:
        raise HTTPException(429, "too_many_requests")


# kto wysyla zapytanie: zalogowany uzytkownik (po sesji) albo adres IP
async def who(request: Request, redis: Redis) -> str:
    sid = request.cookies.get(COOKIE)
    userId = await getSessionUser(redis, sid) if sid else None
    return f"u:{userId}" if userId else f"ip:{clientIp(request)}"


# limit prob: najwyzej `limit` zapytan w oknie `windowS` sekund na uzytkownika albo adres IP
def rateLimit(action: str, limit: int, windowS: int):
    async def check(request: Request, redis: Redis = Depends(getRedis)) -> None:
        await hit(redis, f"rl:{action}:{await who(request, redis)}", limit, windowS)

    return check
