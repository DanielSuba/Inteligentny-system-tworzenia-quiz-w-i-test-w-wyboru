from io import BytesIO

from PIL import Image
from starlette.requests import Request

from app.common.ratelimit import clientIp, who
from app.config import getSettings
from app.db.redis import redis
from tests.helpers import PASSWORD, registerAndLogin


def fakeRequest(forwarded: str | None = None, cookie: str | None = None) -> Request:
    headers = []
    if forwarded:
        headers.append((b"x-forwarded-for", forwarded.encode()))
    if cookie:
        headers.append((b"cookie", cookie.encode()))
    return Request({"type": "http", "headers": headers, "client": ("10.0.0.1", 1234)})


def png() -> bytes:
    out = BytesIO()
    Image.new("RGB", (8, 8), (200, 50, 50)).save(out, "PNG")
    return out.getvalue()


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@ Kto wysyla zapytanie @@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


def test_forwarded_header_only_behind_trusted_proxy(monkeypatch):
    req = fakeRequest("1.2.3.4, 5.6.7.8")
    monkeypatch.setattr(getSettings(), "trustProxy", False)
    assert clientIp(req) == "10.0.0.1"  # naglowek od klienta ignorowany
    monkeypatch.setattr(getSettings(), "trustProxy", True)
    assert clientIp(req) == "5.6.7.8"  # wpis dopisany przez nasze proxy


async def test_logged_in_user_has_own_counter(client, outbox):
    await registerAndLogin(client, outbox)
    cookie = f"qf_session={client.cookies.get('qf_session')}"
    userKey = await who(fakeRequest(cookie=cookie), redis)
    assert userKey.startswith("u:") and await who(fakeRequest(), redis) == "ip:10.0.0.1"


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@ Limity @@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


# zgadywanie hasla jednego konta z wielu adresow: limit na e-mail
async def test_login_limited_per_email_across_ips(client, other, outbox, monkeypatch):
    await registerAndLogin(client, outbox)
    monkeypatch.setattr(getSettings(), "trustProxy", True)
    body = {"email": "ania@example.com", "password": "zle-haslo-999"}
    # 1 udane logowanie przy rejestracji + 9 blednych = 10 prob w limicie
    for i in range(9):
        res = await other.post("/api/auth/login", json=body, headers={"x-forwarded-for": f"9.9.9.{i}"})
        assert res.status_code == 401
    res = await other.post("/api/auth/login", json=body, headers={"x-forwarded-for": "9.9.9.99"})
    assert res.status_code == 429
    # inny e-mail z nowego adresu dziala normalnie
    res = await other.post(
        "/api/auth/login",
        json={"email": "ktos@example.com", "password": PASSWORD},
        headers={"x-forwarded-for": "8.8.8.8"},
    )
    assert res.status_code == 401


async def test_storage_quota_per_user(client, outbox, monkeypatch):
    await registerAndLogin(client, outbox)
    files = {"file": ("a.png", png(), "image/png")}
    assert (
        await client.post("/api/media-items/upload", data={"kind": "image"}, files=files)
    ).status_code == 200
    monkeypatch.setattr(getSettings(), "mediaQuotaMb", 0)
    res = await client.post("/api/media-items/upload", data={"kind": "image"}, files=files)
    assert res.status_code == 413 and res.json()["detail"] == "storage_quota"
