from types import SimpleNamespace as NS

from sqlalchemy import select

from app.ai import embeddings
from app.config import getSettings
from app.db.session import makeSession
from app.generation import chunks as chunks_
from app.sources import service
from app.sources.models import SourceChunk
from tests.helpers import registerAndLogin
from tests.test_sources import TEXT


def chunk(vec, model):
    return NS(embedding=vec, embedModel=model, text="x")


def test_vectors_used_only_from_current_model(monkeypatch):
    monkeypatch.setattr(getSettings(), "embedModel", "nomic")
    assert embeddings.usableVectors([chunk([1, 0], "nomic"), chunk([0, 1], "nomic")])
    assert not embeddings.usableVectors([chunk([1, 0], "nomic"), chunk([0, 1], "inny")])
    assert not embeddings.usableVectors([chunk([1, 0], "nomic"), chunk([0, 1, 0], "nomic")])
    assert not embeddings.usableVectors([chunk(None, None)])
    monkeypatch.setattr(getSettings(), "embedModel", "")
    assert not embeddings.usableVectors([chunk([1, 0], "nomic")])


# fragmenty z wektorami starego modelu: wybor po tekscie, bez pytania serwera o embedding
async def test_old_model_vectors_fall_back_to_text(monkeypatch):
    monkeypatch.setattr(getSettings(), "embedModel", "nowy")
    asked = []

    async def fakeEmbed(texts):
        asked.append(texts)
        return [[1.0, 0.0]]

    monkeypatch.setattr(chunks_, "embed", fakeEmbed)
    chunks = [
        NS(embedding=[0.0, 1.0], embedModel="stary", text="o zabach i plazach"),
        NS(embedding=[1.0, 0.0], embedModel="stary", text="fotosynteza w chloroplastach"),
    ]
    picked = await chunks_.pickChunks(chunks, "fotosynteza", 1)
    assert picked[0].text.startswith("fotosynteza") and asked == []


async def test_reembed_stores_current_model(client, outbox, monkeypatch):
    await registerAndLogin(client, outbox)
    files = {"file": ("a.txt", TEXT.encode(), "text/plain")}
    doc = (await client.post("/api/sources/upload", files=files)).json()
    # bez modelu embeddingow: 409
    res = await client.post(f"/api/sources/{doc['id']}/reembed")
    assert res.status_code == 409 and res.json()["detail"] == "embeddings_unavailable"

    monkeypatch.setattr(getSettings(), "embedModel", "nomic-test")

    async def fakeEmbed(texts):
        return [[0.5, 0.5, 0.0] for _ in texts]

    monkeypatch.setattr(service, "embed", fakeEmbed)
    assert (await client.post(f"/api/sources/{doc['id']}/reembed")).status_code == 200
    async with makeSession() as db:
        rows = (await db.scalars(select(SourceChunk).where(SourceChunk.documentId == doc["id"]))).all()
    assert rows and all(r.embedModel == "nomic-test" and len(r.embedding) == 3 for r in rows)
