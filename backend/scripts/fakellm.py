"""Atrapa LM Studio: serwer zgodny z API OpenAI, ktory udaje modele (bez zadnego modelu AI).

Do sprawdzania generowania i badan, gdy LM Studio jest wylaczone. Odpowiedzi sa losowe,
wiec wyniki takich eksperymentow NIE nadaja sie do pracy.

  python -m uv run python scripts/fakellm.py            # port 1235
  LMSTUDIO_BASE_URL=http://localhost:1235/v1            # ustawic przy starcie backendu
"""

import asyncio
import json
import random
import re

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()
# jakosc modelu: szansa, ze pytanie jest dobre
MODELS = {"atrapa-dobra-12b": 0.9, "atrapa-slaba-3b": 0.55, "atrapa-sedzia": 1.0}
WORD = re.compile(r"[^\W\d_]{5,}")


def between(text: str, tag: str) -> str:
    found = re.findall(rf"<{tag}>\s*(.*?)\s*</{tag}>", text, re.S)
    return found[-1] if found else ""  # ostatni: wczesniejsze sa w przykladach


# @@@@@@@@@@@@@@ Generator @@@@@@@@@@@@@@@


# pytanie z luka: zdanie z materialu bez jednego slowa; slaby model czasem zaznacza zla odpowiedz
def makeQuestion(material: str, topic: str, good: bool, rng: random.Random) -> dict:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", material) if len(WORD.findall(s)) >= 3]
    base = (
        rng.choice(sentences)
        if sentences
        else f"{topic} to zagadnienie numer {rng.randint(1, 999)} z atrapy."
    )
    pool = list(dict.fromkeys(WORD.findall(material or "tlenek azot wapno siarka zelazo miedz")))
    answer = rng.choice(WORD.findall(base))
    wrong = rng.sample([w for w in pool if w != answer] + ["granit", "bazalt", "marmur"], 3)
    options = [{"text": w, "isCorrect": False} for w in wrong] + [{"text": answer, "isCorrect": True}]
    if not good:
        options[0]["isCorrect"], options[3]["isCorrect"] = True, False
    rng.shuffle(options)
    return {
        "question": f"Uzupelnij zdanie: {base.replace(answer, '...', 1)}",
        "type": "single",
        "options": options,
        "acceptedAnswers": [],
        "explanation": "",
        "sourceQuote": base
        if sentences and (good or rng.random() < 0.5)
        else "Tego zdania nie ma w tekscie.",
        "difficulty": rng.randint(1, 3),
        "bloomLevel": rng.choice(["remember", "understand", "apply"]),
        "topic": topic,
    }


# $$$$$$$$$$$$$$$$ Sedzia $$$$$$$$$$$$$$$$


# sedzia wstawia zaznaczona odpowiedz w luke i sprawdza, czy zdanie jest w materiale
def judge(text: str, rng: random.Random) -> dict:
    q = json.loads(text.split("Question (JSON):")[1].split("Return only")[0])
    material = between(text, "material")
    marked = [o["text"] for o in q["options"] if o.get("isCorrect")]
    filled = q["question"].removeprefix("Uzupelnij zdanie: ").replace("...", marked[0] if marked else "", 1)
    ok = filled in material if material else rng.random() < 0.7
    silly = any("oń na rowerze" in o["text"] for o in q["options"])
    high = lambda: rng.choice([4, 5, 5])  # noqa: E731
    return {
        "rationale": "Odpowiedz zgodna z materialem." if ok else "Zaznaczona odpowiedz nie pasuje do zrodla.",
        "correctness": high() if ok else rng.choice([1, 2]),
        "sourceFidelity": high() if ok else rng.choice([1, 2, 3]),
        "unambiguous": ok or rng.random() < 0.5,
        "distractors": 1 if silly else rng.choice([3, 4]),
        "bloom": "remember",
        "language": high(),
        "value": rng.choice([2, 3, 4]),
    }


# %%%%%%%%%%%%%%%%% API %%%%%%%%%%%%%%%%%%


def answer(model: str, messages: list[dict], schema: dict) -> str:
    rng, text = random.Random(), messages[-1]["content"]
    allText = "\n".join(m["content"] for m in messages)
    fields = schema.get("properties", {})
    if "questions" in fields:
        # slaby model czasem oddaje uciety JSON
        if rng.random() > MODELS.get(model, 0.8) + 0.3:
            return '{"questions": [{"question": "Uciete'
        n = int((re.search(r"[Ww]rite (\d+)", text) or re.search(r"(\d+)", text))[1])
        material, topic = between(allText, "material"), between(allText, "topic")
        good = MODELS.get(model, 0.8)
        made = [makeQuestion(material, topic, rng.random() < good, rng) for _ in range(min(n, 20))]
        return json.dumps({"questions": made}, ensure_ascii=False)
    if "correctness" in fields:
        return json.dumps(judge(text, rng), ensure_ascii=False)
    if "concepts" in fields:
        facts = [{"name": f"pojecie {i}", "fact": "fakt z materialu"} for i in range(1, 6)]
        return json.dumps({"concepts": facts})
    # krytyk: pierwsze pytanie zawsze do poprawy
    return json.dumps({"reviews": [{"index": 1, "ok": False, "problems": "Niejasna tresc."}]})


@app.get("/v1/models")
def models():
    return {"object": "list", "data": [{"id": m, "object": "model"} for m in MODELS]}


@app.post("/v1/chat/completions")
async def chat(request: Request):
    body = await request.json()
    schema = body.get("response_format", {}).get("json_schema", {}).get("schema", {})
    text = answer(body["model"], body["messages"], schema)
    head = {"id": "atrapa", "created": 0, "model": body["model"]}
    usage = {"prompt_tokens": len(str(body["messages"])) // 4, "completion_tokens": len(text) // 4}
    usage["total_tokens"] = sum(usage.values())
    await asyncio.sleep(0.2)
    if not body.get("stream"):
        choice = {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": text}}
        return {**head, "object": "chat.completion", "choices": [choice], "usage": usage}

    async def parts():
        for i in range(0, len(text), 200):
            delta = {"index": 0, "delta": {"role": "assistant", "content": text[i : i + 200]}}
            yield {**head, "object": "chat.completion.chunk", "choices": [{**delta, "finish_reason": None}]}
            await asyncio.sleep(0.02)
        end = [{"index": 0, "delta": {}, "finish_reason": "stop"}]
        yield {**head, "object": "chat.completion.chunk", "choices": end, "usage": usage}

    async def lines():
        async for p in parts():
            yield f"data: {json.dumps(p, ensure_ascii=False)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(lines(), media_type="text/event-stream")


if __name__ == "__main__":
    uvicorn.run(app, port=1235, log_level="warning")
