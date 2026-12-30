import csv
import io
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from app.db.session import makeSession
from app.generation import llm
from app.generation.llm import Attempt, CallError
from app.generation.models import GeneratedQuestion, GenerationJob
from app.generation.outputs import Concepts, GenBatch
from app.generation.stale import interruptAll
from app.generation.tasks import broker
from app.research import stats
from app.research.models import Experiment, HumanRating
from app.research.rubric import JudgeOut
from app.research.stale import pauseAll
from tests.fakeai import asked, reply
from tests.helpers import registerAndLogin
from tests.test_calls import longDoc
from tests.test_generation import q

GOOD = {
    "correctness": 5,
    "sourceFidelity": 5,
    "unambiguous": True,
    "distractors": 4,
    "bloom": "remember",
    "language": 5,
    "value": 4,
}


# atrapa generatora i sedziego; behave(nr, schema, messages) moze zwrocic inna odpowiedz albo wyjatek
@pytest.fixture
async def ai(monkeypatch):
    await broker.startup()

    class Fake:
        calls: list = []
        behave = None

    fake = Fake()
    fake.calls = []

    async def callModel(provider, model, key, messages, temperature, onProgress=None, schema=GenBatch):
        fake.calls.append({"model": model, "schema": schema, "text": messages[-1]["content"]})
        special = await fake.behave(len(fake.calls), schema, messages) if fake.behave else None
        if isinstance(special, Exception):
            raise special
        if special is not None:
            return reply(special, 10, 5)
        if schema is JudgeOut:
            return reply(JudgeOut(rationale="Dobre pytanie.", **GOOD), 20, 5)
        # cytat tylko dla materialu (z tematu nie ma czego cytowac)
        quote = "zachodzi w chloroplastach" if "<material>" in messages[-1]["content"] else ""
        batch = GenBatch(questions=[q(f"{uuid.uuid4().hex}?", quote) for _ in range(asked(messages))])
        return reply(batch, 100, 50)

    monkeypatch.setattr(llm, "callModel", callModel)
    return fake


# 2 modele x 2 strategie x (material + temat) po 5 pytan = 8 zadan, 40 pytan
async def newExperiment(client, outbox, **extra):
    await registerAndLogin(client, outbox)
    doc = await longDoc(client, 12)
    body = {
        "name": "Maly eksperyment",
        "sources": [{"kind": "material", "documentId": doc["id"]}, {"kind": "topic", "topic": "Fotosynteza"}],
        "models": [
            {"provider": "lmstudio", "model": "model-a"},
            {"provider": "lmstudio", "model": "model-b"},
        ],
        "strategies": ["zero_shot", "few_shot"],
        "count": 5,
        **extra,
    }
    res = await client.post("/api/experiments", json=body)
    assert res.status_code == 201, res.text
    return res.json(), doc


async def go(client, exp, action="start", **body):
    res = await client.post(f"/api/experiments/{exp['id']}/{action}", json=body or None)
    assert res.status_code == 200, res.text
    return res.json()


async def readCsv(client, exp, kind):
    res = await client.get(f"/api/experiments/{exp['id']}/export/{kind}.csv")
    assert res.status_code == 200
    return list(csv.DictReader(io.StringIO(res.text.lstrip("\ufeff"))))


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@ Eksperyment @@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


async def test_estimate(client, outbox, ai):
    exp, doc = await newExperiment(client, outbox)
    body = {
        "name": "x",
        "sources": [{"kind": "material", "documentId": doc["id"]}],
        "models": [{"provider": "lmstudio", "model": "a"}],
        "strategies": ["zero_shot", "two_step", "critic"],
        "rounds": 2,
        "count": 10,
        "repetitions": 2,
    }
    est = (await client.post("/api/experiments/estimate", json=body)).json()
    # 10 pytan = 2 porcje; na porcje: 1 + 2 + (1 + 2*2) wywolan; razy 2 powtorzenia
    assert est["jobs"] == 6 and est["questions"] == 60 and est["calls"] == 2 * 2 * (1 + 2 + 5)
    assert est["costUsd"] == 0 and est["unknownPrices"] == []
    strange = {**body, "models": [{"provider": "openrouter", "model": "nieznany/model"}]}
    est = (await client.post("/api/experiments/estimate", json=strange)).json()
    assert est["costUsd"] is None and est["unknownPrices"] == ["nieznany/model"]


async def test_small_experiment_end_to_end(client, outbox, ai):
    exp, _ = await newExperiment(client, outbox)
    assert exp["status"] == "ready" and exp["jobs"] == 8 and ai.calls == []
    exp = await go(client, exp)
    assert exp["status"] == "done" and exp["jobsDone"] == 8 and exp["questions"] == 40
    # zadania ida modelami (LM Studio nie przeladowuje modelu co chwile)
    assert [c["model"] for c in ai.calls] == ["model-a"] * 4 + ["model-b"] * 4

    # kazda konfiguracja dostala dokladnie ten sam fragment
    calls = await readCsv(client, exp, "calls")
    chunks = {(c["model"], c["strategy"]): c["source_chunk_id"] for c in calls if c["source_key"] == "s1"}
    assert len(chunks) == 4 and len(set(chunks.values())) == 1 and all(chunks.values())
    # kazde wywolanie ma surowa odpowiedz i skrot; ten sam prompt = ten sam skrot u obu modeli
    assert len(calls) == 8 and all(c["raw_text"] and c["prompt_hash"] for c in calls)

    exp = await go(client, exp, "judge", judges=[{"provider": "lmstudio", "model": "sedzia"}])
    assert exp["status"] == "done" and exp["judges"][0]["done"] == 40 and not exp["judges"][0]["tested"]
    # sedzia nie dowiaduje sie, kto napisal pytanie
    assert not any("model-a" in c["text"] or "few_shot" in c["text"] for c in ai.calls[8:])

    rows = await readCsv(client, exp, "questions")
    assert len(rows) == 40 and {r["strategy"] for r in rows} == {"zero_shot", "few_shot"}
    assert all(r["judge1_correctness"] == "5" and r["judge1_model"] == "sedzia" for r in rows)
    assert {r["grounded"] for r in rows if r["source_mode"] == "material"} == {"1"}
    assert {r["grounded"] for r in rows if r["source_mode"] == "topic"} == {""}

    res = (await client.get(f"/api/experiments/{exp['id']}/results")).json()
    assert len(res["byConfig"]) == 4 and all(r["questions"] == 10 for r in res["byConfig"])
    assert res["byConfig"][0]["judge"]["correctness"] == 5 and res["byConfig"][0]["firstTry"] == 1
    assert {r["label"]: r["questions"] for r in res["byMode"]} == {"material": 20, "topic": 20}


async def test_pause_and_resume(client, outbox, ai):
    exp, _ = await newExperiment(client, outbox)

    async def pauseInThird(n, schema, messages):
        if n == 3:
            assert (await client.post(f"/api/experiments/{exp['id']}/pause")).status_code == 200

    ai.behave = pauseInThird
    now = await go(client, exp)
    assert now["status"] == "paused" and now["jobsDone"] == 3 and len(ai.calls) == 3
    ai.behave = None
    now = await go(client, exp)
    assert now["status"] == "done" and now["jobsDone"] == 8 and len(ai.calls) == 8


# dostawca nie odpowiada: pauza po 3 probach, potem ponowienie tylko utraconych zadan
async def test_provider_errors_pause_then_retry(client, outbox, ai):
    exp, _ = await newExperiment(client, outbox)

    async def down(n, schema, messages):
        return CallError("polaczenie odrzucone", [Attempt(status="api_error", error="polaczenie odrzucone")])

    ai.behave = down
    now = await go(client, exp)
    assert now["status"] == "paused" and now["error"] == "provider_errors" and now["jobsFailed"] == 3
    ai.behave = None
    now = await go(client, exp, "retry")
    assert now["status"] == "done" and now["jobsFailed"] == 0 and now["questions"] == 40
    calls = await readCsv(client, exp, "calls")
    # nieudane wywolania zostaja w eksporcie, oznaczone jako zastapione
    assert [c["status"] for c in calls if c["superseded"] == "1"] == ["api_error"] * 3 and len(calls) == 11


# zly JSON to wynik modelu, a nie awaria: nie da sie go "poprawic" ponowieniem
async def test_bad_answers_are_results(client, outbox, ai):
    exp, _ = await newExperiment(client, outbox)

    async def bad(n, schema, messages):
        if n <= 4:
            return CallError("zly JSON", [Attempt(status="parse_error", error="zly JSON", rawText="{")] * 1)

    ai.behave = bad
    now = await go(client, exp)
    assert now["status"] == "done" and now["jobsFailed"] == 0 and now["questions"] == 20
    res = (await client.get(f"/api/experiments/{exp['id']}/results")).json()
    # model bez zadnego poprawnego pytania tez jest w tabeli
    assert [(r["model"], r["firstTry"]) for r in res["byConfig"]][:2] == [("model-a", 0), ("model-a", 0)]


# strategia dwuetapowa: nieudany krok z pojeciami tez obniza odsetek poprawnych JSON-ow
async def test_first_try_counts_every_generator_step(client, outbox, ai):
    exp, _ = await newExperiment(client, outbox, strategies=["two_step"])

    async def noConcepts(n, schema, messages):
        if schema is Concepts:
            return CallError("zly JSON", [Attempt(status="parse_error", error="zly JSON", rawText="{")])

    ai.behave = noConcepts
    now = await go(client, exp)
    assert now["status"] == "done" and now["questions"] == 0
    res = (await client.get(f"/api/experiments/{exp['id']}/results")).json()
    assert [r["firstTry"] for r in res["byConfig"]] == [0, 0]


async def test_restart_keeps_queue(client, outbox, ai):
    exp, _ = await newExperiment(client, outbox)
    expId = uuid.UUID(exp["id"])
    async with makeSession() as db:
        await db.execute(update(Experiment).values(status="running"))
        first = await db.scalar(select(GenerationJob).limit(1))
        first.status = "running"
        await db.commit()
        await interruptAll(db)
        await pauseAll(db)
        saved = await db.get(Experiment, expId, populate_existing=True)
        assert saved.status == "paused" and saved.error == "interrupted"
    now = (await client.get(f"/api/experiments/{exp['id']}")).json()
    assert now["jobsFailed"] == 1 and sum(r["status"] == "queued" for r in now["runs"]) == 7
    now = await go(client, exp, "retry")
    assert now["status"] == "done" and now["questions"] == 40


async def test_private_and_protected(client, other, outbox, ai):
    exp, doc = await newExperiment(client, outbox)
    exp = await go(client, exp)
    res = await client.delete(f"/api/sources/{doc['id']}")
    assert res.status_code == 409 and res.json()["detail"] == "document_in_experiment"
    async with makeSession() as db:
        gid = await db.scalar(select(GeneratedQuestion.id).limit(1))
    res = await client.post(f"/api/generated/{gid}/accept")
    assert res.status_code == 409 and res.json()["detail"] == "experiment_job"

    await registerAndLogin(other, outbox, email="ola@example.com", username="ola")
    for path in ("", "/results", "/rating", "/export/questions.csv"):
        assert (await other.get(f"/api/experiments/{exp['id']}{path}")).status_code == 404
    assert (await client.delete(f"/api/experiments/{exp['id']}")).status_code == 204
    async with makeSession() as db:
        assert (await db.scalars(select(GenerationJob))).all() == []
    assert (await client.delete(f"/api/sources/{doc['id']}")).status_code == 204


async def test_system_key_limit_pauses(client, outbox, ai, monkeypatch):
    from app.ai.registry import registry
    from app.config import getSettings

    s = getSettings()
    monkeypatch.setattr(s, "allowSystemKeys", True)
    monkeypatch.setattr(s, "openrouterApiKey", "sk-or-v1-systemowy-klucz-testowy")
    monkeypatch.setattr(s, "systemDailyCalls", 3)
    model = next(m["id"] for m in registry() if m["provider"] == "openrouter")
    exp, _ = await newExperiment(client, outbox, models=[{"provider": "openrouter", "model": model}])
    now = await go(client, exp)
    assert now["status"] == "paused" and now["error"] == "daily_limit" and now["jobsDone"] == 3


# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$
# $$$$$$$$$$ Sedzia i kontrole $$$$$$$$$$$
# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$


async def test_controls_check_the_judge(client, outbox, ai):
    exp, _ = await newExperiment(client, outbox)
    await go(client, exp)
    made = (await client.post(f"/api/experiments/{exp['id']}/controls/auto", json={"count": 6})).json()
    assert (
        sorted(c["errorType"] for c in made)
        == ["bad_distractor"] * 2 + ["off_source"] * 2 + ["wrong_answer"] * 2
    )
    wrong = next(c for c in made if c["errorType"] == "wrong_answer")["parsed"]
    good = [o["text"] for o in wrong["options"] if o["isCorrect"]]
    assert len(good) == 1 and good != ["Chloroplasty"] and wrong["explanation"] == ""
    manual = {
        "sourceKey": "s2",
        "errorType": "two_correct",
        "question": {
            "type": "single",
            "text": "Co powstaje w fotosyntezie?",
            "options": [{"text": "Tlen", "isCorrect": True}, {"text": "Glukoza"}],
        },
    }
    assert (await client.post(f"/api/experiments/{exp['id']}/controls", json=manual)).status_code == 201

    # sedzia widzi zle odpowiedzi i dwie poprawne, a absurdalnych opcji i obcego zrodla nie zauwaza
    async def judge(n, schema, messages):
        text = messages[-1]["content"]
        if schema is JudgeOut and '"text": "Chloroplasty",\n   "isCorrect": false' in text:
            return JudgeOut(rationale="Zla odpowiedz.", **{**GOOD, "correctness": 1})
        if schema is JudgeOut and "Co powstaje" in text:
            return JudgeOut(rationale="Dwie poprawne.", **{**GOOD, "unambiguous": False})

    ai.behave = judge
    exp = await go(client, exp, "judge", judges=[{"provider": "lmstudio", "model": "model-a"}])
    assert exp["judges"][0]["controlsDone"] == 7 and exp["judges"][0]["tested"] is True
    quality = (await client.get(f"/api/experiments/{exp['id']}/results")).json()["judges"][0]
    assert quality["detected"] == 3 and quality["controls"] == 7
    assert quality["byType"]["wrong_answer"] == [2, 2] and quality["byType"]["off_source"] == [0, 2]
    # pytania kontrolne nie wchodza do wynikow modeli
    assert len(await readCsv(client, exp, "questions")) == 40
    assert len(await readCsv(client, exp, "controls")) == 7
    # drugie uruchomienie nie ocenia niczego ponownie
    before = len(ai.calls)
    await go(client, exp, "judge", judges=[{"provider": "lmstudio", "model": "model-a"}])
    assert len(ai.calls) == before


async def test_judge_skips_failed_and_can_finish_later(client, outbox, ai):
    exp, _ = await newExperiment(client, outbox)
    await go(client, exp)

    async def oneBad(n, schema, messages):
        if n == 10:
            return CallError("zly JSON", [Attempt(status="parse_error")])

    ai.behave = oneBad
    judges = [{"provider": "lmstudio", "model": "sedzia"}]
    now = await go(client, exp, "judge", judges=judges)
    assert now["status"] == "done" and now["error"] == "judge_partial" and now["judges"][0]["done"] == 39
    ai.behave = None
    now = await go(client, exp, "judge", judges=judges)
    assert now["error"] is None and now["judges"][0]["done"] == 40


# %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
# %%%%%%%%%%%%% Slepa ocena %%%%%%%%%%%%%%
# %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%


def ratingBody(question, **extra):
    return {"questionId": question["id"], "decision": "accept", "durationMs": 9000, **GOOD, **extra}


async def test_blind_rating_and_second_round(client, outbox, ai):
    exp, _ = await newExperiment(client, outbox)
    await go(client, exp)
    url = f"/api/experiments/{exp['id']}"
    assert (await client.get(f"{url}/rating")).json()["detail"] == "no_sample"
    now = (await client.post(f"{url}/sample", json={"size": 8, "repeat": 2})).json()
    assert now["sample"] == 8 and now["resample"] == 2

    # proba warstwowa: po jednym pytaniu z kazdej pary konfiguracja-zrodlo
    async with makeSession() as db:
        saved = await db.get(Experiment, uuid.UUID(exp["id"]))
        jobs = await db.scalars(
            select(GeneratedQuestion.jobId).where(
                GeneratedQuestion.id.in_([uuid.UUID(i) for i in saved.sample])
            )
        )
        assert len(set(jobs.all())) == 8

    first = None
    for i in range(8):
        res = await client.get(f"{url}/rating")
        # odpowiedz API nie zdradza modelu, strategii ani zadania
        raw = res.text
        for secret in (
            "model-a",
            "model-b",
            "zero_shot",
            "few_shot",
            "jobId",
            "bloomLevel",
            "grounded",
            "idx",
        ):
            assert secret not in raw
        state = res.json()
        assert state["round"] == 1 and state["done"] == i and state["total"] == 8
        question = state["question"]
        assert (question["material"] is None) != (question["topic"] is None)
        first = first or question
        saved = await client.post(f"{url}/rating", json=ratingBody(question))
        assert saved.status_code == 200
    # ta sama ocena drugi raz odrzucona, powtorka dopiero po dwoch tygodniach
    assert (await client.post(f"{url}/rating", json=ratingBody(first))).status_code == 409
    state = saved.json()
    assert state["round"] == 2 and state["question"] is None and state["nextAt"] and state["total"] == 2
    # po zrobionych ocenach nie mozna wylosowac nowej proby ani podmieniac pytan
    assert (await client.post(f"{url}/sample", json={"size": 5})).json()["detail"] == "sample_rated"
    assert (await client.post(f"{url}/retry")).json()["detail"] == "sample_exists"

    async with makeSession() as db:
        await db.execute(update(HumanRating).values(createdAt=datetime.now(UTC) - timedelta(days=15)))
        await db.commit()
    for _ in range(2):
        question = (await client.get(f"{url}/rating")).json()["question"]
        body = ratingBody(question, value=2, decision="edit")
        assert (await client.post(f"{url}/rating", json=body)).status_code == 200
    rows = await readCsv(client, exp, "questions")
    twice = [r for r in rows if r["human2_value"]]
    assert len(twice) == 2 and twice[0]["human_value"] == "4" and twice[0]["human2_value"] == "2"
    res = (await client.get(f"{url}/results")).json()
    assert sum(r["rated"] for r in res["byConfig"]) == 8 and res["byConfig"][0]["acceptUnchanged"] == 1
    assert next(a for a in res["selfAgreement"] if a["criterion"] == "value")["n"] == 2


async def test_distractors_required_for_choice(client, outbox, ai):
    exp, _ = await newExperiment(client, outbox)
    await go(client, exp)
    url = f"/api/experiments/{exp['id']}"
    await client.post(f"{url}/sample", json={"size": 1, "repeat": 0})
    question = (await client.get(f"{url}/rating")).json()["question"]
    res = await client.post(f"{url}/rating", json=ratingBody(question, distractors=0))
    assert res.status_code == 422 and res.json()["detail"] == "distractors_required"


# &&&&&&&&&&&&& Quiz testowy &&&&&&&&&&&&&


async def test_quiz_links_answers_with_ratings(client, outbox, ai):
    exp, _ = await newExperiment(client, outbox)
    await go(client, exp)
    body = {"sourceKey": "s1", "count": 8, "title": "Test wiedzy"}
    res = await client.post(f"/api/experiments/{exp['id']}/quiz", json=body)
    assert res.status_code == 201 and res.json()["questions"] == 8
    test = (await client.post(f"/api/quizzes/{res.json()['quizId']}/tests", json={})).json()
    assert test["token"]
    rows = [r for r in await readCsv(client, exp, "questions") if r["quiz_question_ids"]]
    # po rowno: 4 konfiguracje po 2 pytania, wszystkie z jednego zrodla
    configs = [(r["model"], r["strategy"]) for r in rows]
    assert len(rows) == 8 and all(configs.count(c) == 2 for c in configs)
    assert {r["source_key"] for r in rows} == {"s1"}


# ||||||||||||||| Statystyka |||||||||||||||


def test_kappa():
    a, b = [1, 2, 3, 4, 5, 5], [1, 2, 3, 4, 5, 4]
    # wartosci porownane z sklearn.metrics.cohen_kappa_score
    assert stats.kappa(a, a, [1, 2, 3, 4, 5], "quadratic") == 1
    assert stats.kappa(a, b, [1, 2, 3, 4, 5], "quadratic") == pytest.approx(0.9589, abs=1e-3)
    assert stats.kappa(a, b, [1, 2, 3, 4, 5]) == pytest.approx(0.7931, abs=1e-3)
    assert stats.kappa([True, False], [False, True], [False, True]) == -1
    assert stats.kappa([], [], [1]) is None and stats.kappa([5, 5], [5, 5], [1, 2, 3, 4, 5]) is None
