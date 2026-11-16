import json
from types import SimpleNamespace as NS

import instructor
import pytest
from sqlalchemy import select

from app.db.session import makeSession
from app.generation import llm, stream
from app.generation.llm import CallResult
from app.generation.models import GenerationJob
from app.generation.schemas import GenBatch
from app.generation.tasks import broker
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


def fakeStream(chunks, seen: dict):
    async def acompletion(**kw):
        seen.update(kw)

        async def gen():
            for c in chunks:
                yield c

        return gen()

    return acompletion


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@ Strumien @@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


def test_count_done_questions():
    assert stream.countDone("") == 0
    assert stream.countDone('{"questions":[{"question": "A"') == 0
    assert stream.countDone('{"questions":[{"question":"A"},{"question" : "B"') == 1


@pytest.mark.parametrize("tools", [False, True])
async def test_stream_reports_each_question(monkeypatch, tools):
    seen, progress = {}, []
    chunks = chunksOf(json.dumps(BATCH, ensure_ascii=False), tools=tools)
    monkeypatch.setattr(stream.litellm, "acompletion", fakeStream(chunks, seen))
    monkeypatch.setattr(stream.litellm, "stream_chunk_builder", lambda chunks, messages: "completion")

    async def onProgress(n):
        progress.append(n)

    mode = instructor.Mode.TOOLS if tools else instructor.Mode.JSON_SCHEMA
    batch, completion, estimated = await stream.streamBatch(
        "m", mode, [{"role": "user", "content": "x"}], onProgress
    )
    assert len(batch.questions) == 3 and completion == "completion" and not estimated
    assert progress == [1, 2, 3]
    # to samo zapytanie co w Instructorze: schemat odpowiedzi + zuzycie tokenow w strumieniu
    assert seen["stream"] is True and seen["stream_options"] == {"include_usage": True}
    assert ("tools" in seen) == tools and ("response_format" in seen) == (not tools)


async def test_stream_without_usage_is_marked_estimated(monkeypatch):
    chunks = chunksOf(json.dumps(BATCH), usage=False)
    monkeypatch.setattr(stream.litellm, "acompletion", fakeStream(chunks, {}))
    monkeypatch.setattr(stream.litellm, "stream_chunk_builder", lambda chunks, messages: "c")

    async def onProgress(n):
        pass

    *_, estimated = await stream.streamBatch("m", instructor.Mode.JSON_SCHEMA, [], onProgress)
    assert estimated


async def test_broken_stream_falls_back_to_normal_call(monkeypatch):
    async def broken(*a, **k):
        raise ValueError("zly JSON")

    class FakeClient:
        def on(self, *a):
            pass

        class chat:
            class completions:
                @staticmethod
                async def create_with_completion(**kw):
                    usage = NS(prompt_tokens=10, completion_tokens=5)
                    return GenBatch.model_validate(BATCH), NS(usage=usage, provider=None)

    progress = []

    async def onProgress(n):
        progress.append(n)

    monkeypatch.setattr(llm, "streamBatch", broken)
    monkeypatch.setattr(llm.instructor, "from_litellm", lambda *a, **k: FakeClient())
    res = await llm.callModel("lmstudio", "m", None, [], 0.5, onProgress=onProgress)
    assert len(res.batch.questions) == 3 and res.retries == 1 and res.tokensIn == 10
    assert progress == [3]


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@ Postep zadania @@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


# postep zapisany w bazie po kazdym pytaniu (strona recenzji odczytuje go co 1,5 s)
async def test_job_progress_grows_per_question(client, outbox, monkeypatch):
    await broker.startup()
    seen: list[int] = []

    async def fake(provider, model, key, messages, temperature, onProgress=None):
        n = int(messages[1]["content"].split("Write ")[1].split(" ")[0])
        for i in range(1, n + 1):
            await onProgress(i)
            async with makeSession() as db:
                job = await db.scalar(select(GenerationJob).order_by(GenerationJob.createdAt.desc()))
                seen.append(job.progress)
        batch = GenBatch(questions=[q(f"Pytanie {i}?", "") for i in range(n)])
        return CallResult(batch=batch, raw=batch.model_dump(), tokensIn=1, tokensOut=1, tokensEstimated=True)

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
