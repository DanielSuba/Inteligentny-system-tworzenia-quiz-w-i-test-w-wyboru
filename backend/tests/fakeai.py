from app.generation.llm import Attempt, CallResult


# odpowiedz atrapy modelu: retries nieudanych prob (zly JSON) i na koncu dobra
def reply(data, tokensIn=1, tokensOut=1, retries=0, tokensEstimated=False) -> CallResult:
    bad = [
        Attempt(kind="stream", status="parse_error", error="zly JSON", rawText="{") for _ in range(retries)
    ]
    good = Attempt(
        rawText=data.model_dump_json(),
        promptHash="h" * 64,
        tokensIn=tokensIn,
        tokensOut=tokensOut,
        tokensEstimated=tokensEstimated,
        durationMs=5,
    )
    return CallResult(data, [*bad, good])


# o ile pytan prosi prompt ("Write N ...")
def asked(messages) -> int:
    return int(messages[-1]["content"].split("Write ")[1].split(" ")[0])
