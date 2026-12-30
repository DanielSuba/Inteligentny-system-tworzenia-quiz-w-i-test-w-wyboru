import re
from collections.abc import Awaitable, Callable

import instructor
import litellm
from pydantic import BaseModel

from app.generation.outputs import GenBatch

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
def requestArgs(mode: instructor.Mode, messages: list[dict], schema: type[BaseModel] = GenBatch) -> dict:
    _, kwargs = handle_response_model(schema, mode=mode, messages=messages)
    return kwargs


# tekst odpowiedzi (fragment strumienia albo cala wiadomosc): tresc (JSON_SCHEMA)
# albo argumenty narzedzia (TOOLS)
def textOf(part) -> str:
    out = getattr(part, "content", None) or ""
    for call in getattr(part, "tool_calls", None) or []:
        fn = getattr(call, "function", None)
        out += getattr(fn, "arguments", None) or ""
    return out


# wywolanie strumieniowe: postep po kazdym gotowym pytaniu; tekst zbierany w parts,
# zeby po zerwaniu polaczenia zostalo to, co juz przyszlo
async def streamText(args: dict, onProgress: OnProgress, parts: list[str]):
    stream = await litellm.acompletion(stream=True, stream_options={"include_usage": True}, **args)
    chunks, done = [], 0
    async for chunk in stream:
        chunks.append(chunk)
        choices = getattr(chunk, "choices", None) or []
        if choices:
            parts.append(textOf(choices[0].delta))
        now = countDone("".join(parts))
        if now > done:
            done = now
            await onProgress(done)
    # bez "usage" w strumieniu LiteLLM liczy tokeny sam (szacunek, oznaczany w wywolaniu)
    reported = any(getattr(c, "usage", None) for c in chunks)
    return litellm.stream_chunk_builder(chunks, messages=args["messages"]), not reported


# zwykle wywolanie: cala odpowiedz naraz
async def plainText(args: dict, parts: list[str]):
    completion = await litellm.acompletion(**args)
    parts.append(textOf(completion.choices[0].message))
    return completion, getattr(completion, "usage", None) is None
