import random
import uuid

from app.common.storage import Storage
from app.linktest.schemas import TestOption, TestQuestion
from app.media.service import toOut as mediaOut
from app.quizzes.checking import checkOpen
from app.quizzes.models import Quiz


# kopia pytan z chwili tworzenia testu (pozniejsza edycja quizu jej nie zmienia)
def freeze(quiz: Quiz, store: Storage) -> list[dict]:
    out = []
    for q in quiz.questions:
        oa = q.openAnswer
        out.append(
            {
                "id": str(q.id),
                "type": q.type,
                "text": q.text,
                "explanation": q.explanation,
                "media": mediaOut(q.media, store).model_dump(mode="json") if q.media else None,
                "options": [{"id": str(o.id), "text": o.text, "isCorrect": o.isCorrect} for o in q.options],
                "accepted": oa.accepted if oa else [],
                "fuzzyThreshold": oa.fuzzyThreshold if oa else 85,
                "caseSensitive": oa.caseSensitive if oa else False,
                "ignoreAccents": oa.ignoreAccents if oa else True,
                # pochodzenie pytania: do zestawienia z ocenami z etapu 6
                "origin": q.origin,
                "generationJobId": str(q.generationJobId) if q.generationJobId else None,
                "sourceChunkId": str(q.sourceChunkId) if q.sourceChunkId else None,
            }
        )
    return out


# losowa kolejnosc pytan i opcji dla jednego podejscia (zapisywana w podejsciu)
def shuffledOrder(questions: list[dict], rng: random.Random | None = None) -> dict:
    rng = rng or random.Random()
    ids = [q["id"] for q in questions]
    rng.shuffle(ids)
    options = {}
    for q in questions:
        opts = [o["id"] for o in q["options"]]
        # prawda/falsz zostaje w stalej kolejnosci (Prawda, Falsz)
        if q["type"] != "true_false":
            rng.shuffle(opts)
        options[q["id"]] = opts
    return {"questions": ids, "options": options}


# sprawdzenie odpowiedzi na kopii pytania (ta sama logika co w quizie i nauce)
def isCorrect(q: dict, optionIds: list[uuid.UUID], odp: str) -> bool:
    if q["type"] == "open":
        return checkOpen(odp, q["accepted"], q["fuzzyThreshold"], q["caseSensitive"], q["ignoreAccents"])
    good = {o["id"] for o in q["options"] if o["isCorrect"]}
    return {str(i) for i in optionIds} == good


def playerQuestion(q: dict, optionOrder: list[str]) -> TestQuestion:
    byId = {o["id"]: o for o in q["options"]}
    return TestQuestion(
        id=q["id"],
        type=q["type"],
        text=q["text"],
        media=q["media"],
        options=[TestOption(id=byId[i]["id"], text=byId[i]["text"]) for i in optionOrder],
    )


# tekst odpowiedzi do podsumowania (opcje albo wpisany tekst)
def answerTexts(q: dict, answer: dict) -> list[str]:
    if q["type"] == "open":
        return [answer.get("odp", "")] if answer.get("odp") else []
    chosen = set(answer.get("optionIds", []))
    return [o["text"] for o in q["options"] if o["id"] in chosen]


def correctTexts(q: dict) -> list[str]:
    if q["type"] == "open":
        return q["accepted"][:1]
    return [o["text"] for o in q["options"] if o["isCorrect"]]
