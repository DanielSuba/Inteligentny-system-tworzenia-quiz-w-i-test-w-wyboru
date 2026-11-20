from app.auth.security import hashToken
from app.auth.sessions import COOKIE, SESS, USER_SESS
from app.db.redis import redis
from tests.helpers import PASSWORD, registerAndLogin, tokenFrom


def sessKey(client) -> str:
    return SESS + hashToken(client.cookies.get(COOKIE))


async def login(client, password=PASSWORD):
    res = await client.post("/api/auth/login", json={"email": "ania@example.com", "password": password})
    assert res.status_code == 200, res.text


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@ Waznosc sesji @@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


async def test_using_session_does_not_extend_it(client, outbox):
    await registerAndLogin(client, outbox)
    key = sessKey(client)
    await redis.expire(key, 100)  # jakby od logowania minelo prawie 30 dni
    assert (await client.get("/api/me")).status_code == 200
    assert 0 < await redis.ttl(key) <= 100


async def test_user_set_outlives_every_session(client, other, outbox):
    await registerAndLogin(client, outbox)
    await login(other)
    userId = await redis.get(sessKey(client))
    for _ in range(3):
        await client.get("/api/me")
        await other.get("/api/me")
    setTtl = await redis.ttl(USER_SESS + userId)
    assert setTtl >= await redis.ttl(sessKey(client)) and setTtl >= await redis.ttl(sessKey(other))
    assert len(await redis.smembers(USER_SESS + userId)) == 2


async def test_change_password_logs_out_other_sessions(client, other, outbox):
    await registerAndLogin(client, outbox)
    await login(other)
    new = "nowe-haslo-456"
    res = await client.post("/api/me/change-password", json={"currentPassword": PASSWORD, "newPassword": new})
    assert res.status_code == 200
    assert (await other.get("/api/me")).status_code == 401
    assert (await client.get("/api/me")).status_code == 200  # biezaca sesja zostaje


async def test_reset_password_logs_out_all_sessions(client, other, outbox):
    await registerAndLogin(client, outbox)
    await login(other)
    await other.post("/api/auth/logout")
    await client.post("/api/auth/forgot-password", json={"email": "ania@example.com"})
    res = await other.post(
        "/api/auth/reset-password", json={"token": tokenFrom(outbox[-1]), "password": "nowe-haslo-456"}
    )
    assert res.status_code == 200
    assert (await client.get("/api/me")).status_code == 401
