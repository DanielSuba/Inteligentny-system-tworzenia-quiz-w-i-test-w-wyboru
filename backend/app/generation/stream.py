import re
from collections.abc import Awaitable, Callable

import instructor
import litellm

from app.generation.schemas import GenBatch

try:
    from instructor.processing.response import handle_response_model
except ImportError:  # starsze wersje Instructora
    from instructor.process_response import handle_response_model

# poczatek kolejnego pytania w skladanym JSON-ie
QUESTION_KEY = re.compile(r'"question"\s*:')

OnProgress = Callable[[int], Awaitable[None]]


# ile pytan jest juz gotowych: kazde nowe "question" zamyka poprzednie
def countDone(text: str) -> int:
    return max(0, len(QUESTION_KEY.findall(text)) - 1)


# argumenty zapytania takie same jak w Instructorze (ten sam schemat i tryb, porownywalne badania)
def requestArgs(mode: instructor.Mode, messages: list[dict]) -> dict:
    _, kwargs = handle_response_model(GenBatch, mode=mode, messages=messages)
    return kwargs


# tekst odpowiedzi z fragmentu strumienia: tresc (JSON_SCHEMA) albo argumenty narzedzia (TOOLS)
def deltaText(chunk) -> str:
    choices = getattr(chunk, "choices", None) or []
    if not choices:
        return ""
    delta = choices[0].delta
    out = getattr(delta, "content", None) or ""
    for call in getattr(delta, "tool_calls", None) or []:
        fn = getattr(call, "function", None)
        out += getattr(fn, "arguments", None) or ""
    return out


# wywolanie strumieniowe: postep po kazdym gotowym pytaniu, na koncu walidacja schematem GenBatch
async def streamBatch(
    model: str, mode: instructor.Mode, messages: list[dict], onProgress: OnProgress, **params
):
    stream = await litellm.acompletion(
        model=model,
        stream=True,
        stream_options={"include_usage": True},
        **requestArgs(mode, messages),
        **params,
    )
    text, chunks, done = "", [], 0
    async for chunk in stream:
        chunks.append(chunk)
        text += deltaText(chunk)
        now = countDone(text)
        if now > done:
            done = now
            await onProgress(done)
    batch = GenBatch.model_validate_json(text)
    if len(batch.questions) > done:
        await onProgress(len(batch.questions))
    # bez "usage" w strumieniu LiteLLM liczy tokeny sam (szacunek, oznaczany w zadaniu)
    reported = any(getattr(c, "usage", None) for c in chunks)
    completion = litellm.stream_chunk_builder(chunks, messages=messages)
    return batch, completion, not reported
