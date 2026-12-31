import json
import re

from pydantic import ValidationError

from app.external.schemas import FileError, FileQuestion, QuestionFile

MAX_ERRORS = 50
FENCE = re.compile(r"```[a-zA-Z]*\s*\n(.*?)```", re.DOTALL)


# plik nie do przyjecia: lista bledow dla uzytkownika
class BadFile(Exception):
    def __init__(self, errors: list[FileError]):
        super().__init__("import_invalid")
        self.errors = errors


# usuwa znaki, ktorych nie przyjmie baza (NUL, polowki par zastepczych)
def clean(v):
    if isinstance(v, str):
        return v.replace("\x00", "").encode("utf-8", "ignore").decode()
    if isinstance(v, list):
        return [clean(x) for x in v]
    if isinstance(v, dict):
        return {clean(k): clean(x) for k, x in v.items()}
    return v


# miejsca, w ktorych czat mogl umiescic JSON: caly tekst, blok kodu, od pierwszej do ostatniej klamry
def candidates(text: str) -> list[str]:
    out = [text, *sorted(FENCE.findall(text), key=len, reverse=True)]
    for a, b in ("{}", "[]"):
        i, j = text.find(a), text.rfind(b)
        if 0 <= i < j:
            out.append(text[i : j + 1])
    return out


def readJson(text: str):
    text = text.strip().lstrip("\ufeff").strip()
    fallback = None
    for part in candidates(text):
        try:
            data = json.loads(part, strict=False)
        except (ValueError, RecursionError):
            continue
        if isinstance(data, list) and all(isinstance(q, dict) for q in data):
            data = {"questions": data}  # sama lista pytan tez jest w porzadku
        if isinstance(data, dict) and "questions" in data:
            return data
        fallback = fallback or data
    if fallback is not None:
        return fallback
    # blad wskazujemy w tekscie od pierwszej klamry, bo wczesniej moze byc zwykle zdanie
    start = max(0, text.find("{"))
    try:
        json.loads(text[start:], strict=False)
        info = ""
    except json.JSONDecodeError as e:
        info = str(text.count("\n", 0, start) + e.lineno)
    except (ValueError, RecursionError):
        info = ""
    raise BadFile([FileError(code="json", info=info)])


# blad pydantic -> numer pytania, pole i kod
def toError(e: dict) -> FileError:
    loc, kind, ctx = list(e["loc"]), e["type"], e.get("ctx") or {}
    if loc[:1] == ["schemaVersion"]:
        return FileError(field="schemaVersion", code="version")
    if loc in ([], ["questions"]) and kind != "too_long":
        return FileError(code="noQuestions")
    number = loc[1] + 1 if len(loc) > 1 else None
    field = ""
    for part in loc[2:]:
        field += f"[{part + 1}]" if isinstance(part, int) else f".{part}" if field else str(part)
    code, info = "badType", ""
    if kind == "missing":
        code = "missing"
    elif kind == "string_too_short":
        code = "empty"
    elif kind == "string_too_long":
        code, info = "tooLong", str(ctx["max_length"])
    elif kind == "too_long":
        code, info = "tooMany", str(ctx["max_length"])
    elif kind == "literal_error":
        code, info = "badValue", str(ctx["expected"]).replace("'", "").replace(" or ", ", ")
    elif loc[-1] == "difficulty":
        code, info = "badValue", "1, 2, 3"
    return FileError(question=number, field=field, code=code, info=info)


# tekst z czatu albo pliku -> pytania; BadFile z lista bledow, gdy cos nie pasuje do formatu
def readFile(text: str) -> list[FileQuestion]:
    data = clean(readJson(text))
    try:
        return QuestionFile.model_validate(data).questions
    except ValidationError as e:
        raise BadFile([toError(x) for x in e.errors()[:MAX_ERRORS]]) from None
