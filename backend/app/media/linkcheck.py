import asyncio
import re
from dataclasses import dataclass
from typing import Literal
from urllib.parse import quote, unquote, urljoin, urlparse

import httpx
from fastapi import HTTPException

from app.media.service import isSoundcloud, spotifyId, youtubeId
from app.sources.fetcher import MAX_REDIRECTS, checkUrl, pinnedTransport

TIMEOUT = 8  # sekund na jeden link
TOTAL = 45  # sekund na wszystkie linki z pliku
PARALLEL = 5
IMAGE_WIDTH = 1280  # obrazy z Commons bywaja ogromne: bierzemy pomniejszone

# notFound: nie ma takiego adresu, wrongType: cos innego niz obraz/dzwiek/wideo,
# noEmbed: autor zabronil odtwarzania poza serwisem, unreachable: serwer nie odpowiada albo odmawia
LinkError = Literal["invalid", "notFound", "wrongType", "noEmbed", "unreachable"]


@dataclass
class Checked:
    url: str
    title: str = ""
    error: LinkError | None = None
    unverified: bool = False  # serwis nie wpuszcza programow: sprawdzi przegladarka recenzenta


# nazwa pliku z linku Wikimedia Commons: strona pliku, bezposredni adres albo miniatura
def commonsFile(url: str) -> str | None:
    p = urlparse(url)
    host = p.hostname or ""
    if host in ("commons.wikimedia.org", "commons.m.wikimedia.org"):
        m = re.match(r"^/wiki/(?:File:|Special:FilePath/|Special:Redirect/file/)(.+)$", unquote(p.path))
    elif host == "upload.wikimedia.org":
        # czaty myla katalogi (a/a8), a sama nazwa pliku zwykle jest dobra
        m = re.match(r"^/wikipedia/commons/(?:thumb/)?\w/\w\w/([^/]+)", unquote(p.path))
    else:
        return None
    return m.group(1) if m else None


# adres, ktory przegladarka pokaze od razu
def directUrl(kind: str, url: str) -> str:
    name = commonsFile(url)
    if not name:
        return url
    width = f"?width={IMAGE_WIDTH}" if kind == "image" else ""
    return (
        f"https://commons.wikimedia.org/wiki/Special:FilePath/{quote(name.replace(' ', '_'), safe='')}{width}"
    )


# adres oEmbed serwisu (mowi, czy utwor istnieje i jaki ma tytul); None = zwykly plik
def oembedUrl(url: str) -> str | None:
    vid = youtubeId(url)[0]
    if vid:
        target = quote(f"https://www.youtube.com/watch?v={vid}", safe="")
        return f"https://www.youtube.com/oembed?format=json&url={target}"
    if isSoundcloud(url):
        return f"https://soundcloud.com/oembed?format=json&url={quote(url, safe='')}"
    if spotifyId(url):
        target = quote(f"https://open.spotify.com/{spotifyId(url)}", safe="")
        return f"https://open.spotify.com/oembed?url={target}"
    return None


# otwiera adres (tylko publiczne IP, kazde przekierowanie sprawdzane): kod, typ i ewentualnie JSON;
# tresci pliku nie pobieramy
async def probe(url: str, wantJson: bool = False) -> tuple[int, str, dict]:
    pins: dict[str, str] = {}
    async with httpx.AsyncClient(
        timeout=TIMEOUT, follow_redirects=False, transport=pinnedTransport(pins), trust_env=False
    ) as client:
        for _ in range(MAX_REDIRECTS + 1):
            pins[urlparse(url).hostname or ""] = await checkUrl(url)
            async with client.stream("GET", url, headers={"User-Agent": "ApocryphaBot/0.1"}) as res:
                if res.is_redirect:
                    url = urljoin(url, res.headers.get("location", ""))
                    continue
                body = b""
                if wantJson and res.status_code == 200:
                    async for part in res.aiter_bytes():
                        body += part
                        if len(body) > 100_000:
                            return res.status_code, "", {}
                data = httpx.Response(200, content=body).json() if body else {}
                ctype = res.headers.get("content-type", "").split(";")[0].strip().lower()
                return res.status_code, ctype, data if isinstance(data, dict) else {}
    return 0, "", {}


def statusError(status: int, embed: bool) -> LinkError | None:
    if status == 200:
        return None
    if embed and status in (401, 403):
        return "noEmbed"
    return "notFound" if status in (400, 404, 410) else "unreachable"


# pasuje typ pliku do rodzaju mediow; .ogg bywa podawany jako application/ogg
def typeFits(kind: str, ctype: str) -> bool:
    return ctype.startswith(f"{kind}/") or (kind != "image" and ctype == "application/ogg")


# sprawdza jeden link: czy dziala i czy to naprawde obraz, dzwiek albo wideo
async def checkLink(kind: str, url: str) -> Checked:
    try:
        if urlparse(url).scheme not in ("http", "https") or not urlparse(url).hostname:
            return Checked(url, error="invalid")
        embed = oembedUrl(url)
        # YouTube jako muzyka albo wideo, SoundCloud i Spotify tylko jako muzyka
        if embed and (kind == "image" or (kind == "video" and not youtubeId(url)[0])):
            return Checked(url, error="wrongType")
        if embed:
            status, _, data = await asyncio.wait_for(probe(embed, True), TIMEOUT)
            return Checked(url, str(data.get("title") or "")[:200], statusError(status, True))
        url = directUrl(kind, url)
        if len(url) > 2000:
            return Checked(url, error="invalid")
        name = commonsFile(url)
        if name:
            # Wikimedia odmawia automatom, wiec jej nie odpytujemy
            return Checked(url, name.replace("_", " ")[:200], unverified=True)
        status, ctype, _ = await asyncio.wait_for(probe(url), TIMEOUT)
        if status in (401, 403, 429):
            return Checked(url, unverified=True)
        error = statusError(status, False) or (None if typeFits(kind, ctype) else "wrongType")
        return Checked(url, error=error)
    except HTTPException as e:
        return Checked(url, error="notFound" if e.detail == "url_unreachable" else "invalid")
    except (httpx.HTTPError, httpx.InvalidURL, TimeoutError, OSError):
        return Checked(url, error="unreachable")
    except ValueError:
        return Checked(url, error="invalid")


# sprawdza wiele linkow naraz, z limitem czasu na calosc
async def checkLinks(links: list[tuple[str, str]]) -> list[Checked]:
    gate = asyncio.Semaphore(PARALLEL)

    async def one(kind: str, url: str) -> Checked:
        async with gate:
            return await checkLink(kind, url)

    if not links:
        return []
    tasks = [asyncio.create_task(one(*x)) for x in links]
    _, late = await asyncio.wait(tasks, timeout=TOTAL)
    for task in late:
        task.cancel()
    return [
        Checked(url, error="unreachable") if task in late else task.result()
        for task, (_, url) in zip(tasks, links, strict=True)
    ]
