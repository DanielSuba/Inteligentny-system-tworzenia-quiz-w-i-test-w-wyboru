import json
from types import SimpleNamespace as NS

import pytest
from sqlalchemy import select

from app.db.session import makeSession
from app.generation import llm, stream
from app.generation.models import GenerationJob
from app.generation.outputs import GenBatch
from app.generation.tasks import broker
from tests.fakeai import asked, reply
from tests.test_generation import jobBody, q, setup

BATCH = {"questions": [q("Pytanie pierwsze?"), q("Pytanie drugie?"), q("Pytanie trzecie?")]}


# fragmenty strumienia jak z LiteLLM: tekst po kawalku, na koncu zuzycie tokenow
def chunksOf(text: str, size: int = 25, usage: bool = True, tools: bool = False):
    out = []
    for i in range(0, len(text), size):
        part = text[i : i + size]
        if tools:
            delta = NS(content=None, tool_calls=[NS(function=NS(arguments=part))])
        else:
            delta = NS(content=part, tool_calls=None)
        out.append(NS(choices=[NS(delta=delta)], usage=None))
    if usage:
        out.append(NS(choices=[], usage=NS(prompt_tokens=100, completion_tokens=50)))
    return out


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@ Strumien @@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


def test_count_done_questions():
    assert stream.countDone("") == 0
    assert stream.countDone('{"questions":[{"question": "A"') == 0
    assert stream.countDone('{"questions":[{"question":"A"},{"question" : "B"') == 1


# atrapa LiteLLM: kolejne odpowiedzi (lista fragmentow = strumien, tekst = zwykla odpowiedz, wyjatek = blad)
def fakeLite(monkeypatch, answers: list, seen: list):
    async def acompletion(**kw):
        seen.append(kw)
        answer = answers[len(seen) - 1]
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, str):
            message = NS(content=answer, tool_calls=None)
            usage = NS(prompt_tokens=10, completion_tokens=5)
            return NS(choices=[NS(message=message, finish_reason="stop")], usage=usage, provider="Fake")

        async def gen():
            for c in answer:
                yield c

        return gen()

    whole = NS(usage=NS(prompt_tokens=100, completion_tokens=50), choices=[NS(finish_reason="stop")])
    monkeypatch.setattr(stream.litellm, "acompletion", acompletion)
    monkeypatch.setattr(stream.litellm, "stream_chunk_builder", lambda chunks, messages: whole)


async def call(progress=None, provider="lmstudio", **kw):
    async def onProgress(n):
        progress.append(n)

    messages = [{"role": "user", "content": "x"}]
    return await llm.callModel(
        provider,
        "m",
        "sk-tajny-klucz-123456",
        messages,
        0.5,
        onProgress if progress is not None else None,
        **kw,
    )


@pytest.mark.parametrize("tools", [False, True])
async def test_stream_reports_each_question(monkeypatch, tools):
    seen, progress = [], []
    text = json.dumps(BATCH, ensure_ascii=False)
    fakeLite(monkeypatch, [chunksOf(text, tools=tools)], seen)
    res = await call(progress, "openai" if tools else "lmstudio")
    assert len(res.data.questions) == 3 and progress == [1, 2, 3]
    a = res.attempts[0]
    assert len(res.attempts) == 1 and a.kind == "stream" and a.status == "ok" and a.rawText == text
    assert a.tokensIn == 100 and a.tokensOut == 50 and not a.tokensEstimated and a.finishReason == "stop"
    # to samo zapytanie co w Instructorze: schemat odpowiedzi + zuzycie tokenow w strumieniu
    assert seen[0]["stream"] is True and seen[0]["stream_options"] == {"include_usage": True}
    assert ("tools" in seen[0]) == tools and ("response_format" in seen[0]) == (not tools)


async def test_stream_without_usage_is_marked_estimated(monkeypatch):
    fakeLite(monkeypatch, [chunksOf(json.dumps(BATCH), usage=False)], [])
    assert (await call([])).attempts[0].tokensEstimated


async def test_broken_stream_falls_back_to_normal_call(monkeypatch):
    progress = []
    fakeLite(monkeypatch, [ValueError("strumien nieobslugiwany"), json.dumps(BATCH)], [])
    res = await call(progress)
    assert [(a.kind, a.status) for a in res.attempts] == [("stream", "api_error"), ("fallback", "ok")]
    assert res.attempts[1].actualProvider == "Fake" and progress == [3]


# zly JSON: surowy tekst zostaje w probie, model dostaje opis bledu i poprawia
async def test_bad_json_is_kept_and_repaired(monkeypatch):
    seen = []
    fakeLite(monkeypatch, ['{"questions": [', "```json\n" + json.dumps(BATCH) + "\n```"], seen)
    res = await call()
    first, second = res.attempts
    assert (first.kind, first.status, first.rawText) == ("plain", "parse_error", '{"questions": [')
    assert second.status == "ok" and "invalid" in seen[1]["messages"][-1]["content"]
    assert first.promptHash != second.promptHash


async def test_all_attempts_failed(monkeypatch):
    fakeLite(monkeypatch, ["zle", "zle", "zle"], [])
    with pytest.raises(llm.CallError) as e:
        await call()
    assert [a.status for a in e.value.attempts] == ["parse_error"] * 3


# nowe modele potrafia odrzucic temperature: druga proba bez niej, w zapisie widac brak
async def test_temperature_rejected(monkeypatch):
    seen = []
    fakeLite(monkeypatch, [ValueError("temperature is not supported"), json.dumps(BATCH)], seen)
    res = await call()
    assert [a.temperature for a in res.attempts] == [0.5, None] and "temperature" not in seen[1]


# skrot: ten sam fragment i ustawienia = ten sam skrot; klucz API i model nie maja na niego wplywu
async def test_prompt_hash(monkeypatch):
    fakeLite(monkeypatch, [json.dumps(BATCH)] * 4, [])
    a, b = (await call()).attempts[0], (await call()).attempts[0]
    assert a.promptHash == b.promptHash and len(a.promptHash) == 64


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@ Postep zadania @@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


# postep zapisany w bazie po kazdym pytaniu (strona recenzji odczytuje go co 1,5 s)
async def test_job_progress_grows_per_question(client, outbox, monkeypatch):
    await broker.startup()
    seen: list[int] = []

    async def fake(provider, model, key, messages, temperature, onProgress=None, schema=None):
        n = asked(messages)
        for i in range(1, n + 1):
            await onProgress(i)
            async with makeSession() as db:
                job = await db.scalar(select(GenerationJob).order_by(GenerationJob.createdAt.desc()))
                seen.append(job.progress)
        batch = GenBatch(questions=[q(f"Pytanie {i}?", "") for i in range(n)])
        return reply(batch, tokensIn=1, tokensOut=1, tokensEstimated=True)

    monkeypatch.setattr(llm, "callModel", fake)
    quiz, doc = await setup(client, outbox)
    job = (
        await client.post(
            "/api/generation/jobs",
            json=jobBody(quiz, doc, mode="topic", topic="Fotosynteza", documentIds=[], count=4),
        )
    ).json()
    assert seen == [25, 50, 75, 99]
    job = (await client.get(f"/api/generation/jobs/{job['id']}")).json()
    assert job["status"] == "done" and job["progress"] == 100 and job["tokensEstimated"] is True
