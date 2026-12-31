import json
import re
from functools import cache
from pathlib import Path

from pydantic import ValidationError
from rapidfuzz import fuzz

from app.ai.embeddings import cosine
from app.quizzes.schemas import QuestionIn

GROUNDED_MIN = 90  # od tylu % podobienstwa cytat uznajemy za znaleziony w materiale
DUP_TEXT = 88  # podobienstwo tekstu pytan (bez embeddingow)
DUP_EMBED = 0.92  # podobienstwo cosinusowe embeddingow
TF_WORDS = {"prawda", "fałsz", "falsz", "true", "false"}
COPY_MIN = 85  # od tylu % podobienstwa pytanie/cytat uznajemy za przepisane z przykladu few-shot
COPIED = "pytanie przepisane z przykładu w prompcie, a nie z materiału"
EXAMPLES = Path(__file__).resolve().parent.parent / "ai" / "prompts" / "examples"


def norm(text: str) -> str:
    text = re.sub(r"[^\w\s]", " ", text.casefold())
    return re.sub(r"\s+", " ", text).strip()


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@ Zgodnosc ze zrodlem @@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


# czy cytat z odpowiedzi modelu naprawde wystepuje w materiale (po normalizacji albo prawie doslownie)
def grounding(quote: str, material: str) -> tuple[bool, float]:
    q, m = norm(quote), norm(material)
    if len(q) < 8:
        return False, 0.0
    if q in m:
        return True, 100.0
    score = fuzz.partial_ratio(q, m)
    return score >= GROUNDED_MIN, round(score, 1)


# teksty z przykladow few-shot (wszystkie jezyki): material i pytania
@cache
def exampleTexts() -> tuple[str, list[str]]:
    material, questions = [], []
    for f in sorted(EXAMPLES.glob("*.json")):
        ex = json.loads(f.read_text(encoding="utf-8"))
        material.append(ex.get("material", ""))
        questions += [q.get("question", "") for q in ex.get("questions", [])]
    return norm(" ".join(material)), [norm(q) for q in questions]


# pytanie przepisane z przykladow (model skopiowal wzor zamiast pytac o material);
# gdy cytat jest w materiale, to nie kopia (material moze byc na ten sam temat co przyklad)
def copiedExample(q: dict, grounded: bool | None) -> bool:
    if grounded:
        return False
    material, questions = exampleTexts()
    text, quote = norm(q.get("question", "")), norm(q.get("sourceQuote", ""))
    if any(fuzz.ratio(text, other) >= COPY_MIN for other in questions):
        return True
    return len(quote) >= 8 and fuzz.partial_ratio(quote, material) >= COPY_MIN


# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$
# $$$$$$$$$$$$$$$ Duplikaty $$$$$$$$$$$$$$$
# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$


# zwraca tresc pytania, ktorego to jest duplikatem (embeddingi albo podobienstwo tekstu)
def findDuplicate(
    text: str, vec: list[float] | None, others: list[tuple[str, list[float] | None]]
) -> str | None:
    for other, otherVec in others:
        if vec and otherVec and cosine(vec, otherVec) >= DUP_EMBED:
            return other
        if fuzz.token_sort_ratio(norm(text), norm(other)) >= DUP_TEXT:
            return other
    return None


# %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
# %%%%%%%%%%%% Reguly typow pytan %%%%%%%%%%%%
# %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%


# dopasowanie od modelu: nazwy grup zamieniane na numery wiader (puste = pulapka); zwraca blad albo None
def fillMatch(data: dict, parsed: dict) -> str | None:
    data["buckets"] = [str(b)[:100] for b in parsed.get("buckets", [])]
    index = {norm(b): i for i, b in enumerate(data["buckets"])}
    for o, raw in zip(data["options"], parsed.get("options", []), strict=True):
        name = norm(raw.get("bucket") or "")
        if name and name not in index:
            return f"dopasowanie: element w nieznanej grupie ({raw['bucket'][:60]})"
        o["bucket"], o["isCorrect"] = index.get(name), False
    return None


# pytanie z modelu -> dane jak z edytora; bledy jako lista komunikatow (te same reguly co w edytorze)
def toQuestionIn(parsed: dict) -> tuple[QuestionIn | None, list[str]]:
    data = {
        "type": parsed.get("type"),
        "text": (parsed.get("question") or "")[:500],
        "explanation": (parsed.get("explanation") or "")[:1000],
        "difficulty": parsed.get("difficulty") or 2,
        "category": (parsed.get("category") or "").strip()[:50] or None,
        # link sprawdzony przy wczytaniu pliku z czatu
        "mediaId": ((parsed.get("media") or {}).get("item") or {}).get("id"),
        "options": [
            {"text": o.get("text", "")[:200], "isCorrect": bool(o.get("isCorrect"))}
            for o in parsed.get("options", [])
        ],
        "accepted": parsed.get("acceptedAnswers", []) if parsed.get("type") == "open" else [],
    }
    if data["type"] == "open":
        data["options"] = []
    if data["type"] == "match":
        error = fillMatch(data, parsed)
        if error:
            return None, [error]
    # prawda/falsz od modelu musi miec odpowiedzi "Prawda"/"Falsz" (modele czasem podaja tu zwykle opcje)
    if data["type"] == "true_false" and {norm(o["text"]) for o in data["options"]} - TF_WORDS:
        return None, ["prawda/falsz: odpowiedzi musza brzmiec Prawda i Fałsz"]
    try:
        return QuestionIn(**data), []
    except ValidationError as e:
        return None, [err["msg"].removeprefix("Value error, ") for err in e.errors()]


# tekst pytania do liczenia, jak mocno recenzent je poprawil
def asText(q: dict) -> str:
    buckets = q.get("buckets") or []

    # wiadro jako nazwa: model podaje nazwe, edytor numer
    def mark(o: dict) -> str:
        b = o.get("bucket")
        name = buckets[b] if isinstance(b, int) and b < len(buckets) else b
        return f"->{name}" if name else "*" if o.get("isCorrect") else ""

    opts = " | ".join(f"{o.get('text', '')}{mark(o)}" for o in q.get("options", []))
    acc = " | ".join(q.get("accepted", q.get("acceptedAnswers", [])))
    return f"{q.get('text', q.get('question', ''))} || {opts} || {acc} || {q.get('explanation', '')}"
