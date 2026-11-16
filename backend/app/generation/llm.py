from dataclasses import dataclass, field

import instructor
import litellm

from app.config import getSettings
from app.generation.schemas import GenBatch
from app.generation.stream import OnProgress, streamBatch

litellm.suppress_debug_info = True

# nazwy dostawcow w LiteLLM
PREFIX = {
    "openrouter": "openrouter",
    "openai": "openai",
    "anthropic": "anthropic",
    "google": "gemini",
    "lmstudio": "lm_studio",
}


@dataclass
class CallResult:
    batch: GenBatch
    raw: dict
    tokensIn: int = 0
    tokensOut: int = 0
    retries: int = 0
    cost: float | None = None
    actualProvider: str | None = None
    tokensEstimated: bool = False  # dostawca nie podal zuzycia w strumieniu
    extra: dict = field(default_factory=dict)


def usageOf(completion) -> tuple[int, int]:
    usage = getattr(completion, "usage", None)
    return getattr(usage, "prompt_tokens", 0) or 0, getattr(usage, "completion_tokens", 0) or 0


def costOf(completion) -> float | None:
    try:
        return litellm.completion_cost(completion_response=completion) or None
    except Exception:
        return None


# jedno wywolanie modelu z wymuszonym schematem odpowiedzi;
# z onProgress: strumien (postep po kazdym pytaniu), przy problemie zwykle wywolanie z ponowieniami
async def callModel(
    provider: str,
    model: str,
    apiKey: str | None,
    messages: list[dict],
    temperature: float,
    onProgress: OnProgress | None = None,
) -> CallResult:
    # LM Studio przyjmuje tylko response_format typu json_schema (tryb JSON_SCHEMA w Instructorze)
    mode = instructor.Mode.JSON_SCHEMA if provider == "lmstudio" else instructor.Mode.TOOLS
    extra = {"api_key": apiKey} if apiKey else {}
    if provider == "lmstudio":
        extra = {"api_base": getSettings().lmstudioBaseUrl, "api_key": "lm-studio"}
    params = {"temperature": temperature, "max_tokens": 6000, **extra}
    fullName = f"{PREFIX[provider]}/{model}"

    failed: list[str] = []
    if onProgress:
        try:
            batch, completion, estimated = await streamBatch(fullName, mode, messages, onProgress, **params)
            return result(batch, completion, retries=0, estimated=estimated)
        except Exception as e:
            # strumien nieobslugiwany albo zly JSON: liczymy to jak jedno ponowienie
            failed.append(str(e)[:200])

    client = instructor.from_litellm(litellm.acompletion, mode=mode)
    errors: list[str] = []
    client.on("parse:error", lambda e: errors.append(str(e)[:200]))
    batch, completion = await client.chat.completions.create_with_completion(
        model=fullName, messages=messages, response_model=GenBatch, max_retries=2, **params
    )
    if onProgress:
        await onProgress(len(batch.questions))
    return result(batch, completion, retries=len(errors) + len(failed))


def result(batch: GenBatch, completion, retries: int, estimated: bool = False) -> CallResult:
    tin, tout = usageOf(completion)
    return CallResult(
        batch=batch,
        raw=batch.model_dump(),
        tokensIn=tin,
        tokensOut=tout,
        retries=retries,
        cost=costOf(completion),
        # OpenRouter zwraca, ktory dostawca faktycznie odpowiedzial (wazne w badaniach)
        actualProvider=getattr(completion, "provider", None),
        tokensEstimated=estimated,
    )
