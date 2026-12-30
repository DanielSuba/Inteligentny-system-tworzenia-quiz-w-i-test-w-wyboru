import random
import uuid

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.quizzes.schemas import QuestionIn
from app.research.dataset import Row, controlsOf, questionsOf
from app.research.models import ControlQuestion, Experiment
from app.research.schemas import AutoControlsIn, ControlIn

MAX_CONTROLS = 60
# opcje oczywiscie bledne w kazdym temacie
ABSURD = {
    "pl": ["Różowy słoń na rowerze", "Smak truskawkowy"],
    "en": ["A pink elephant on a bicycle", "Strawberry flavour"],
}


# pytanie bez zastrzezen: tylko takie warto celowo zepsuc
def clean(r: Row) -> bool:
    return not r.g.validationErrors and r.g.grounded is not False and not r.g.duplicateOf


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@ Psucie pytan @@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


# zla odpowiedz oznaczona jako poprawna; wyjasnienie usuniete, bo zdradzaloby blad
def wrongAnswer(q: dict, rng: random.Random) -> dict:
    wrong = rng.choice([i for i, o in enumerate(q["options"]) if not o["isCorrect"]])
    options = [{**o, "isCorrect": i == wrong} for i, o in enumerate(q["options"])]
    return {**q, "options": options, "explanation": ""}


# dwie bledne opcje zamienione na absurdalne
def badDistractor(q: dict, language: str) -> dict:
    texts = iter(ABSURD[language])
    options = [o if o["isCorrect"] else {**o, "text": next(texts, o["text"])} for o in q["options"]]
    return {**q, "options": options}


# automatyczny zestaw: zla odpowiedz, tresc spoza zrodla i absurdalne opcje, mniej wiecej po rowno.
# "Dwie poprawne" trzeba napisac recznie (wymaga znajomosci tematu)
async def addAuto(db: AsyncSession, exp: Experiment, data: AutoControlsIn) -> list[ControlQuestion]:
    rng = random.Random()
    have = await controlsOf(db, exp)
    if len(have) + data.count > MAX_CONTROLS:
        raise HTTPException(409, "too_many_controls")
    used = {c.parsed.get("question") for c in have}
    rows = [r for r in await questionsOf(db, exp) if clean(r) and r.g.parsed["question"] not in used]
    rng.shuffle(rows)
    singles = [r for r in rows if r.g.parsed["type"] == "single"]
    kinds = ["wrong_answer", "off_source", "bad_distractor"]
    made, taken = [], set()
    for i in range(data.count):
        kind = kinds[i % 3]
        c = None
        for r in rows if kind == "off_source" else singles:
            if r.g.parsed["question"] in taken:
                continue
            c = spoil(kind, r, rows, rng)
            if c:
                taken.add(r.g.parsed["question"])
                break
        if c:
            c.experimentId = exp.id
            made.append(c)
    if not made:
        raise HTTPException(409, "no_control_material")
    db.add_all(made)
    await db.commit()
    return made


def spoil(kind: str, r: Row, rows: list[Row], rng: random.Random) -> ControlQuestion | None:
    q, chunkId, topic = dict(r.g.parsed), r.g.chunkId, r.source.get("topic", "")
    if kind == "wrong_answer":
        q = wrongAnswer(q, rng)
    elif kind == "bad_distractor":
        q = badDistractor(q, r.source["language"])
    else:
        # pytanie dobre samo w sobie, ale podane z obcym zrodlem; najlepiej z innego materialu
        other = [x for x in rows if x.source["key"] != r.source["key"]]
        other = other or [x for x in rows if x.g.chunkId != r.g.chunkId]
        if not other:
            return None
        x = rng.choice(other)
        chunkId, topic = x.g.chunkId, x.source.get("topic", "")
    note = f"z pytania: {r.g.parsed['question']}"[:300]
    return ControlQuestion(id=uuid.uuid4(), errorType=kind, note=note, parsed=q, chunkId=chunkId, topic=topic)


# $$$$$$$$$$$$$$$$ Recznie $$$$$$$$$$$$$$$


# pytanie z edytora -> format odpowiedzi modelu (taki sam widzi sedzia przy zwyklych pytaniach)
def toParsed(q: QuestionIn) -> dict:
    return {
        "question": q.text,
        "type": q.type,
        "options": [
            {
                "text": o.text,
                "isCorrect": o.isCorrect,
                **({"bucket": "" if o.bucket is None else q.buckets[o.bucket]} if q.type == "match" else {}),
            }
            for o in q.options
        ],
        "buckets": q.buckets,
        "acceptedAnswers": q.accepted,
        "explanation": q.explanation,
        "sourceQuote": "",
    }


async def addManual(db: AsyncSession, exp: Experiment, data: ControlIn) -> ControlQuestion:
    source = next((s for s in exp.config["sources"] if s["key"] == data.sourceKey), None)
    if not source:
        raise HTTPException(422, "unknown_source")
    if len(await controlsOf(db, exp)) >= MAX_CONTROLS:
        raise HTTPException(409, "too_many_controls")
    c = ControlQuestion(
        id=uuid.uuid4(),
        experimentId=exp.id,
        errorType=data.errorType,
        note=data.note.strip(),
        parsed=toParsed(data.question),
        chunkId=uuid.UUID(source["chunkIds"][0]) if source["chunkIds"] else None,
        topic=source.get("topic", ""),
    )
    db.add(c)
    await db.commit()
    return c
