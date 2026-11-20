import pytest

from app.ai.registry import registry
from app.config import getSettings
from app.generation import llm
from app.generation.llm import CallResult
from app.generation.schemas import GenBatch
from app.generation.tasks import broker
from tests.helpers import registerAndLogin
from tests.test_generation import q
from tests.test_quizzes import newQuiz

# model z rejestru (dozwolony na kluczu systemowym)
ALLOWED = next(m for m in registry() if m["provider"] == "openrouter")["id"]


@pytest.fixture(autouse=True)
async def systemKey(monkeypatch):
    await broker.startup()
    s = getSettings()
    monkeypatch.setattr(s, "allowSystemKeys", True)
    monkeypatch.setattr(s, "openrouterApiKey", "sk-or-v1-systemowy-klucz-testowy")
    monkeypatch.setattr(s, "systemDailyCalls", 12)

    async def fake(provider, model, key, messages, temperature, onProgress=None):
        n = int(messages[1]["content"].split("Write ")[1].split(" ")[0])
        batch = GenBatch(questions=[q(f"Pytanie {i}?") for i in range(n)])
        return CallResult(batch=batch, raw=batch.model_dump(), tokensIn=1, tokensOut=1)

    monkeypatch.setattr(llm, "callModel", fake)


def body(quiz, **extra):
    return {
        "quizId": quiz["id"],
        "provider": "openrouter",
        "model": ALLOWED,
        "mode": "topic",
        "topic": "Fotosynteza",
        "count": 10,
        "types": ["single"],
        **extra,
    }


async def test_system_key_only_allows_registry_models(client, outbox):
    await registerAndLogin(client, outbox)
    quiz = await newQuiz(client)
    res = await client.post("/api/generation/jobs", json=body(quiz, model="openai/najdrozszy-model"))
    assert res.status_code == 400 and res.json()["detail"] == "model_not_allowed"
    assert (await client.post("/api/generation/jobs", json=body(quiz))).status_code == 201


async def test_own_key_allows_any_model(client, outbox, monkeypatch):
    from app.generation import router

    async def ownKey(db, userId, provider):
        return ("sk-or-v1-wlasny-klucz-uzytkownika", "user")

    monkeypatch.setattr(router, "keyForUse", ownKey)
    await registerAndLogin(client, outbox)
    quiz = await newQuiz(client)
    res = await client.post("/api/generation/jobs", json=body(quiz, model="dowolny/model-spoza-listy"))
    assert res.status_code == 201


async def test_limit_counts_model_calls_not_jobs(client, outbox):
    await registerAndLogin(client, outbox)
    quiz = await newQuiz(client)
    # z tematu 50 pytan = 5 wywolan (po 10 na wywolanie)
    assert (await client.post("/api/generation/jobs", json=body(quiz, count=50))).status_code == 201  # 5
    assert (await client.post("/api/generation/jobs", json=body(quiz, count=50))).status_code == 201  # 10
    res = await client.post("/api/generation/jobs", json=body(quiz, count=30))  # +3 = 13 > 12
    assert res.status_code == 429 and res.json()["detail"] == "daily_limit"
    # odrzucone zadanie nie zuzywa limitu: 2 wywolania jeszcze sie mieszcza
    assert (await client.post("/api/generation/jobs", json=body(quiz, count=20))).status_code == 201


async def test_regenerate_counts_and_respects_limit(client, outbox, monkeypatch):
    await registerAndLogin(client, outbox)
    quiz = await newQuiz(client)
    job = (await client.post("/api/generation/jobs", json=body(quiz, count=10))).json()  # 1 wywolanie
    job = (await client.get(f"/api/generation/jobs/{job['id']}")).json()
    gid = job["questions"][0]["id"]
    assert (await client.post(f"/api/generated/{gid}/regenerate")).status_code == 200  # 2

    monkeypatch.setattr(getSettings(), "systemDailyCalls", 2)
    gid = job["questions"][1]["id"]
    res = await client.post(f"/api/generated/{gid}/regenerate")
    assert res.status_code == 429 and res.json()["detail"] == "daily_limit"


def test_planned_calls_per_mode():
    import uuid

    from app.generation.limits import plannedCalls
    from app.generation.schemas import JobIn

    base = {"quizId": uuid.uuid4(), "provider": "openrouter", "model": ALLOWED, "count": 50}
    material = JobIn(**base, mode="material", documentIds=[uuid.uuid4()])
    topic = JobIn(**base, mode="topic", topic="Fotosynteza")
    assert plannedCalls(material) == 10 and plannedCalls(topic) == 5
