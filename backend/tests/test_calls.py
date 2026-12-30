import uuid

import pytest
from sqlalchemy import select

from app.db.session import makeSession
from app.generation import checks, llm
from app.generation.llm import Attempt, CallError
from app.generation.models import GeneratedQuestion, GenerationCall, GenerationJob
from app.generation.outputs import Concepts, GenBatch, MatchBatch, Reviews, batchSchema
from app.generation.strategies import STRATEGIES, GenRequest, base
from app.generation.tasks import broker
from tests.fakeai import asked, reply
from tests.test_generation import jobBody, q, setup
from tests.test_sources import TEXT


@pytest.fixture(autouse=True)
async def queue():
    await broker.startup()


# atrapa: zapisuje wywolania, pytania maja kolejne numery; answer(nr, schema) moze zwrocic cos innego
def fakeModel(monkeypatch, answer=None):
    seen = []

    async def fake(provider, model, key, messages, temperature, onProgress=None, schema=GenBatch):
        seen.append({"model": model, "schema": schema, "messages": messages, "text": messages[-1]["content"]})
        special = answer(len(seen), schema) if answer else None
        if isinstance(special, Exception):
            raise special
        if special is not None:
            return reply(special, tokensIn=len(seen) * 10, tokensOut=len(seen))
        n = asked(messages)
        batch = GenBatch(questions=[q(f"Pytanie {uuid.uuid4().hex}?") for _ in range(n)])
        return reply(batch, tokensIn=len(seen) * 10, tokensOut=len(seen))

    monkeypatch.setattr(llm, "callModel", fake)
    return seen


async def run(client, quiz, doc, **extra):
    res = await client.post("/api/generation/jobs", json=jobBody(quiz, doc, **extra))
    assert res.status_code == 201, res.text
    jobId = uuid.UUID(res.json()["id"])
    async with makeSession() as db:
        job = await db.get(GenerationJob, jobId)
        calls = (
            await db.scalars(
                select(GenerationCall).where(GenerationCall.jobId == jobId).order_by(GenerationCall.idx)
            )
        ).all()
        found = (
            await db.scalars(
                select(GeneratedQuestion)
                .where(GeneratedQuestion.jobId == jobId)
                .order_by(GeneratedQuestion.idx)
            )
        ).all()
    return job, calls, found


# material z tyloma fragmentami, ile trzeba (kazdy ok. 800 tokenow)
async def longDoc(client, times: int):
    text = "\n\n".join(f"Rozdzial {i}. {TEXT * 3}" for i in range(times))
    res = await client.post("/api/sources/upload", files={"file": ("b.txt", text.encode(), "text/plain")})
    return res.json()


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@ G1: wywolania @@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


async def test_each_call_has_row_and_sums_match(client, outbox, monkeypatch):
    fakeModel(monkeypatch)
    quiz, doc = await setup(client, outbox)
    job, calls, found = await run(client, quiz, doc, count=15)
    assert [c.tokensIn for c in calls] == [10, 20, 30] and [c.idx for c in calls] == [0, 1, 2]
    assert all(c.durationMs == 5 and c.status == "ok" and c.rawText.startswith("{") for c in calls)
    assert job.calls == 3 and job.tokensIn == 60 and job.tokensOut == 6 and job.apiFailures == 0
    assert [g.callId for g in found] == [calls[i // 5].id for i in range(15)]


async def test_failed_call_keeps_raw_text(client, outbox, monkeypatch):
    def answer(n, schema):
        if n == 1:
            bad = Attempt(status="parse_error", error="zly JSON", rawText='{"quest', tokensIn=7)
            return CallError("zly JSON", [bad])
        if n == 2:
            return CallError("limit", [Attempt(status="api_error", error="limit zapytan")])

    fakeModel(monkeypatch, answer)
    quiz, doc = await setup(client, outbox)
    job, calls, found = await run(client, quiz, doc, count=15)
    assert [c.status for c in calls] == ["parse_error", "api_error", "ok"]
    assert calls[0].rawText == '{"quest' and calls[0].tokensIn == 7
    # zla odpowiedz modelu to wynik, a blad dostawcy to strata do powtorzenia
    assert job.status == "done" and job.apiFailures == 1 and len(found) == 5
    assert job.tokensIn == 7 + 30


# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$
# $$$$$$$$$$$$ G2: skrot promptu $$$$$$$$$$$
# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$


def test_template_change_changes_job_hash(monkeypatch):
    s = STRATEGIES["few_shot"]
    before = s.templateHash("material", "pl", ["single"])
    assert before == s.templateHash("material", "pl", ["single"])
    assert before != s.templateHash("topic", "pl", ["single"])
    assert before != STRATEGIES["zero_shot"].templateHash("material", "pl", ["single"])
    real = base.prompt

    def changed(name):
        t = real(name)
        return type(t)(t.template + " Nowa zasada.") if name == base.SYSTEM else t

    monkeypatch.setattr(base, "prompt", changed)
    assert s.templateHash("material", "pl", ["single"]) != before


# %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
# %%%%%%%%%%%% G3: bez powtorek %%%%%%%%%%%%
# %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%


async def test_one_chunk_later_calls_see_earlier_questions(client, outbox, monkeypatch):
    seen = fakeModel(monkeypatch)
    quiz, doc = await setup(client, outbox)
    assert doc["chunks"] == 1
    _, calls, found = await run(client, quiz, doc, count=15)
    texts = [g.parsed["question"] for g in found]
    assert "already exist" not in seen[0]["text"] and calls[0].avoid == []
    assert all(t in seen[1]["text"] for t in texts[:5]) and calls[1].avoid == texts[:5]
    assert all(t in seen[2]["text"] for t in texts[:10]) and calls[2].avoid == texts[:10]

    await client.post(f"/api/generated/{found[0].id}/regenerate")
    assert all(t in seen[3]["text"] for t in texts)


async def test_enough_chunks_none_used_twice(client, outbox, monkeypatch):
    seen = fakeModel(monkeypatch)
    quiz, _ = await setup(client, outbox)
    doc = await longDoc(client, 20)
    assert doc["chunks"] >= 5
    _, calls, _ = await run(client, quiz, doc, count=15)
    assert len({c.chunkId for c in calls}) == 3
    assert not any("already exist" in s["text"] for s in seen)


# &&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&
# &&&&&&&&&&&&&&& Strategie &&&&&&&&&&&&&&&
# &&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&


async def test_two_step(client, outbox, monkeypatch):
    points = Concepts(concepts=[{"name": "Tlen", "fact": "Tlen jest produktem ubocznym."}])
    seen = fakeModel(monkeypatch, lambda n, schema: points if schema is Concepts else None)
    quiz, doc = await setup(client, outbox)
    job, calls, found = await run(client, quiz, doc, count=5, strategy="two_step")
    assert [c.step for c in calls] == ["concepts", "questions"]
    assert "1. Tlen: Tlen jest produktem ubocznym." in seen[1]["text"]
    assert job.promptVersion == "two_step.v1+system.v2+material.v2" and len(found) == 5


async def test_critic_fixes_only_flagged(client, outbox, monkeypatch):
    def answer(n, schema):
        if schema is Reviews:
            bad = [{"index": 2, "ok": False, "problems": "Dwie poprawne."}] if n == 2 else []
            return Reviews(reviews=[{"index": 1, "ok": True}, *bad])
        if n == 3:
            return GenBatch(questions=[q("Poprawione pytanie?")])

    seen = fakeModel(monkeypatch, answer)
    quiz, doc = await setup(client, outbox)
    critic = {"provider": "lmstudio", "model": "krytyk"}
    extra = {"count": 3, "strategy": "critic", "rounds": 2, "critic": critic}
    job, calls, found = await run(client, quiz, doc, **extra)
    # runda 1: uwaga i poprawka, runda 2: bez uwag, wiec koniec
    assert [(c.step, c.round, c.model) for c in calls] == [
        ("questions", 0, "qwen"),
        ("critique", 1, "krytyk"),
        ("revise", 1, "qwen"),
        ("critique", 2, "krytyk"),
    ]
    assert found[1].parsed["question"] == "Poprawione pytanie?" and found[1].callId == calls[2].id
    assert found[0].callId == found[2].callId == calls[0].id
    assert "Dwie poprawne." in seen[2]["text"] and job.params["critic"] == critic


# nieudana krytyka nie kasuje pytan z pierwszej rundy
async def test_critic_failure_keeps_questions(client, outbox, monkeypatch):
    def answer(n, schema):
        if schema is Reviews:
            return CallError("limit", [Attempt(status="api_error", error="limit")])

    fakeModel(monkeypatch, answer)
    quiz, doc = await setup(client, outbox)
    job, calls, found = await run(client, quiz, doc, count=3, strategy="critic")
    assert job.status == "done" and len(found) == 3 and [c.status for c in calls] == ["ok", "api_error"]


# %%%%%%%%%%%%%% Dopasowanie %%%%%%%%%%%%%%

MATCH = {
    "question": "Przyporządkuj zwierzęta.",
    "type": "match",
    "buckets": ["Ssaki", "Ptaki"],
    "options": [
        {"text": "Kot", "bucket": "ssaki"},
        {"text": "Orzeł", "bucket": "Ptaki"},
        {"text": "Karp", "bucket": ""},
    ],
}


def test_match_from_model():
    data, errors = checks.toQuestionIn(MatchBatch(questions=[MATCH]).model_dump()["questions"][0])
    assert errors == [] and [o.bucket for o in data.options] == [0, 1, None]
    wrong = {**MATCH, "options": [*MATCH["options"], {"text": "Żaba", "bucket": "Płazy"}]}
    assert checks.toQuestionIn(wrong)[0] is None and "Płazy" in checks.toQuestionIn(wrong)[1][0]
    # ta sama tresc od modelu (nazwy) i z edytora (numery) nie liczy sie jako poprawka
    same = {**MATCH, "options": [{**MATCH["options"][0], "bucket": "Ssaki"}, *MATCH["options"][1:]]}
    assert checks.asText(same) == checks.asText(data.model_dump())


def test_match_only_when_asked():
    assert batchSchema(["single"]) is GenBatch and batchSchema(["single", "match"]) is MatchBatch
    s = STRATEGIES["few_shot"]
    plain = s.messages(GenRequest(3, ["single"], 0, "pl"), "tekst")[0]["content"]
    match = s.messages(GenRequest(3, ["match"], 0, "pl"), "tekst")[0]["content"]
    assert "buckets" not in plain and "buckets" in match and "Never reuse" in plain


async def test_match_accepted_into_quiz(client, outbox, monkeypatch):
    fakeModel(monkeypatch, lambda n, schema: MatchBatch(questions=[MATCH]))
    quiz, doc = await setup(client, outbox)
    _, _, found = await run(client, quiz, doc, count=1, types=["match"])
    res = await client.post(f"/api/generated/{found[0].id}/accept")
    assert res.status_code == 200 and res.json()["buckets"] == ["Ssaki", "Ptaki"]
    assert [o["bucket"] for o in res.json()["options"]] == [0, 1, None]
