import asyncio
import ipaddress
import socket
from urllib.parse import urljoin, urlparse

import httpcore
import httpx
from fastapi import HTTPException

MAX_BYTES = 5 * 1024 * 1024
MAX_REDIRECTS = 5

# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@ Ochrona przed SSRF @@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


# czy adres IP jest publiczny (nie localhost, nie siec prywatna, nie metadane chmury)
def isPublic(ip: str) -> bool:
    addr = ipaddress.ip_address(ip)
    if addr.version == 6 and addr.ipv4_mapped:
        addr = addr.ipv4_mapped
    return addr.is_global and not addr.is_multicast


# rozwiazanie nazwy bez blokowania petli asyncio
async def lookup(host: str, port: int) -> list[str]:
    infos = await asyncio.get_running_loop().getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return [info[4][0] for info in infos]


# sprawdza adres przed pobraniem: tylko http/https i tylko publiczne IP; zwraca adres do polaczenia
async def checkUrl(url: str) -> str:
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise HTTPException(400, "invalid_url")
    try:
        ips = await lookup(p.hostname, p.port or (443 if p.scheme == "https" else 80))
    except socket.gaierror as e:
        raise HTTPException(400, "url_unreachable") from e
    if not ips or not all(isPublic(ip) for ip in ips):
        raise HTTPException(400, "url_blocked")
    return ips[0]


# @@@@@@@@@@@@@@ Przypiety adres @@@@@@@@@@@@@@


# polaczenie TCP tylko z adresem sprawdzonym wczesniej (DNS rozwiazywany raz: bez DNS rebinding);
# adres w URL, naglowek Host i SNI zostaja z nazwa, wiec HTTPS dziala normalnie
class PinnedBackend(httpcore.AsyncNetworkBackend):
    def __init__(self, pins: dict[str, str]):
        self.pins = pins
        self.inner = httpcore.AnyIOBackend()

    async def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        ip = self.pins.get(host)
        if not ip:
            raise httpcore.ConnectError("adres nie zostal sprawdzony")
        return await self.inner.connect_tcp(ip, port, timeout, local_address, socket_options)

    async def connect_unix_socket(self, *a, **k):
        raise httpcore.ConnectError("gniazda lokalne sa zablokowane")

    async def sleep(self, seconds: float) -> None:
        await self.inner.sleep(seconds)


def pinnedTransport(pins: dict[str, str]) -> httpx.AsyncHTTPTransport:
    transport = httpx.AsyncHTTPTransport()
    transport._pool = httpcore.AsyncConnectionPool(network_backend=PinnedBackend(pins))
    return transport


# pobiera strone; kazde przekierowanie jest sprawdzane i przypinane od nowa, rozmiar i czas ograniczone
async def fetchPage(url: str) -> tuple[str, str]:
    pins: dict[str, str] = {}
    # trust_env=False: zmienne HTTP_PROXY nie moga ominac przypietego adresu
    transport = pinnedTransport(pins)
    async with httpx.AsyncClient(
        timeout=10, follow_redirects=False, transport=transport, trust_env=False
    ) as client:
        for _ in range(MAX_REDIRECTS + 1):
            pins[urlparse(url).hostname or ""] = await checkUrl(url)
            try:
                async with client.stream("GET", url, headers={"User-Agent": "ApocryphaBot/0.1"}) as res:
                    if res.is_redirect:
                        url = urljoin(url, res.headers.get("location", ""))
                        continue
                    if res.status_code >= 400:
                        raise HTTPException(400, "url_unreachable")
                    body = b""
                    async for part in res.aiter_bytes():
                        body += part
                        if len(body) > MAX_BYTES:
                            raise HTTPException(413, "file_too_large")
                    ctype = res.headers.get("content-type", "")
                    return url, body.decode(
                        res.encoding or "utf-8", errors="replace"
                    ) if "html" in ctype or "text" in ctype else ""
            except httpx.HTTPError as e:
                raise HTTPException(400, "url_unreachable") from e
    raise HTTPException(400, "too_many_redirects")
