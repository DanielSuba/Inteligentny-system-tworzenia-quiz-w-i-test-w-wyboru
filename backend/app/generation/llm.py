import hashlib
import json
import time
from dataclasses import dataclass, field

import instructor
import litellm
from pydantic import BaseModel, ValidationError

from app.common.safety import redact
from app.config import getSettings
from app.generation.outputs import GenBatch
from app.generation.stream import OnProgress, plainText, requestArgs, streamText

litellm.suppress_debug_info = True

MAX_TRIES = 3  # strumien + zwykle wywolania, razem najwyzej tyle prob
MAX_TOKENS = 6000

# nazwy dostawcow w LiteLLM
PREFIX = {
    "openrouter": "openrouter",
    "openai": "openai",
    "anthropic": "anthropic",
    "google": "gemini",
    "lmstudio": "lm_studio",
}


# jedna proba wywolania modelu = jeden wiersz w generation_calls (takze nieudana)
@dataclass
class Attempt:
    kind: str = "plain"  # stream / fallback (po nieudanej probie) / plain
    status: str = "ok"  # ok / parse_error / api_error
    error: str | None = None
    rawText: str = ""
    promptHash: str = ""
    temperature: float | None = None  # None: model nie przyjmuje temperatury
    tokensIn: int = 0
    tokensOut: int = 0
    tokensEstimated: bool = False  # dostawca nie podal zuzycia
    cost: float | None = None
    durationMs: int = 0
    actualProvider: str | None = None
    finishReason: str | None = None


@dataclass
class CallResult:
    data: BaseModel
    attempts: list[Attempt] = field(default_factory=list)


# wszystkie proby zawiodly; proby zostaja do zapisu w bazie
class CallError(Exception):
    def __init__(self, message: str, attempts: list[Attempt]):
        super().__init__(message)
        self.attempts = attempts


# skrot tego, co naprawde idzie do modelu: wiadomosci, schemat odpowiedzi, tryb i parametry
def promptHash(args: dict) -> str:
    text = json.dumps(args, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(text.encode()).hexdigest()


def fillUsage(a: Attempt, completion, estimated: bool) -> None:
    usage = getattr(completion, "usage", None)
    a.tokensIn = getattr(usage, "prompt_tokens", 0) or 0
    a.tokensOut = getattr(usage, "completion_tokens", 0) or 0
    a.tokensEstimated = estimated
    # OpenRouter zwraca, ktory dostawca faktycznie odpowiedzial (wazne w badaniach)
    a.actualProvider = getattr(completion, "provider", None)
    choices = getattr(completion, "choices", None) or []
    a.finishReason = getattr(choices[0], "finish_reason", None) if choices else None
    try:
        a.cost = litellm.completion_cost(completion_response=completion) or None
    except Exception:
        a.cost = None


# czesc nowych modeli odrzuca parametr temperatury: wtedy powtarzamy bez niego
def rejectsTemperature(e: Exception) -> bool:
    return "temperature" in str(e).lower()


# niektore modele oddaja JSON w bloku ``` mimo wymuszonego schematu
def cleanJson(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1].rsplit("```", 1)[0]
    return text


# polaczenie z dostawca (poza skrotem promptu: tu jest klucz API)
def connection(provider: str, model: str, apiKey: str | None) -> dict:
    out = {"model": f"{PREFIX[provider]}/{model}"}
    if provider == "lmstudio":
        return {**out, "api_base": getSettings().lmstudioBaseUrl, "api_key": "lm-studio"}
    return {**out, "api_key": apiKey} if apiKey else out


# wywolanie modelu z wymuszonym schematem odpowiedzi. Z onProgress: najpierw strumien (postep po kazdym
# pytaniu). Po zlym JSON-ie model dostaje opis bledu i probuje jeszcze raz. Kazda proba zapisana osobno.
async def callModel(
    provider: str,
    model: str,
    apiKey: str | None,
    messages: list[dict],
    temperature: float | None,
    onProgress: OnProgress | None = None,
    schema: type[BaseModel] = GenBatch,
) -> CallResult:
    # LM Studio przyjmuje tylko response_format typu json_schema (tryb JSON_SCHEMA w Instructorze)
    mode = instructor.Mode.JSON_SCHEMA if provider == "lmstudio" else instructor.Mode.TOOLS
    conn = connection(provider, model, apiKey)
    attempts: list[Attempt] = []
    current, useStream = list(messages), onProgress is not None

    while len(attempts) < MAX_TRIES:
        args = {**requestArgs(mode, current, schema), "max_tokens": MAX_TOKENS}
        if temperature is not None:
            args["temperature"] = temperature
        kind = "stream" if useStream else "fallback" if attempts else "plain"
        a = Attempt(kind=kind, promptHash=promptHash(args), temperature=temperature)
        attempts.append(a)
        parts: list[str] = []
        start = time.monotonic()
        try:
            call = {**args, **conn}
            completion, estimated = await (
                streamText(call, onProgress, parts) if useStream else plainText(call, parts)
            )
            fillUsage(a, completion, estimated)
        except Exception as e:
            a.status, a.error = "api_error", redact(str(e))[:1000]
            if temperature is not None and rejectsTemperature(e):
                temperature = None
                continue
            if not useStream:
                break
            useStream = False  # strumien nieobslugiwany albo zerwany: zwykle wywolanie
            continue
        finally:
            a.durationMs = int((time.monotonic() - start) * 1000)
            a.rawText = redact("".join(parts))
        text = "".join(parts)
        try:
            data = schema.model_validate_json(cleanJson(text))
        except ValidationError as e:
            a.status, a.error = "parse_error", redact(str(e))[:1000]
            fix = f"The JSON was invalid:\n{str(e)[:1000]}\nReturn the corrected, complete JSON only."
            current = [
                *messages,
                {"role": "assistant", "content": text or "(empty)"},
                {"role": "user", "content": fix},
            ]
            useStream = False
            continue
        if onProgress and hasattr(data, "questions"):
            await onProgress(len(data.questions))
        return CallResult(data, attempts)
    raise CallError(attempts[-1].error or "model_error", attempts)
