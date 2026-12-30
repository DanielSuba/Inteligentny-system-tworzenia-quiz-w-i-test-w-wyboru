import uuid

from app.generation.models import GenerationJob
from app.generation.schemas import JobIn
from app.generation.strategies import STRATEGIES

PARAMS = {"count", "types", "difficulty", "language", "temperature", "topic", "focus"}


# nowe zadanie w kolejce; params: wszystko, od czego zalezy wynik (do powtorzenia i analizy)
def newJob(
    userId: uuid.UUID, data: JobIn, keySource: str, quizId: uuid.UUID | None, extra: dict | None = None
) -> GenerationJob:
    strategy = STRATEGIES[data.strategy]
    params = data.model_dump(mode="json", include=PARAMS)
    if data.strategy == "critic":
        params["rounds"] = data.rounds
        params["critic"] = data.critic.model_dump() if data.critic else None
    return GenerationJob(
        id=uuid.uuid4(),
        userId=userId,
        quizId=quizId,
        sourceMode=data.mode,
        strategy=data.strategy,
        provider=data.provider,
        model=data.model,
        keySource=keySource,
        promptVersion=strategy.versionOf(data.mode),
        promptHash=strategy.templateHash(data.mode, data.language, data.types),
        params={**params, **(extra or {})},
        documentIds=data.documentIds if data.mode == "material" else [],
        status="queued",
        progress=0,
        calls=0,
        apiFailures=0,
        tokensIn=0,
        tokensOut=0,
        tokensEstimated=False,
        durationMs=0,
        retries=0,
    )
