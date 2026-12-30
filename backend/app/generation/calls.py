import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.apikeys.service import keyForUse
from app.common.safety import redact
from app.generation import llm
from app.generation.llm import Attempt, CallError
from app.generation.models import GenerationCall, GenerationJob
from app.generation.outputs import GenBatch
from app.sources.models import SourceChunk


# klucz dostawcy albo blad no_api_key (LM Studio nie wymaga klucza)
async def keyFor(db: AsyncSession, userId: uuid.UUID, provider: str) -> str | None:
    if provider == "lmstudio":
        return None
    found = await keyForUse(db, userId, provider)
    if not found:
        raise RuntimeError("no_api_key")
    return found[0]


# wywoluje model dla strategii i zapisuje kazda probe jako wiersz generation_calls;
# sumy w zadaniu (tokeny, koszt, ponowienia) rosna razem z wierszami
class Asker:
    def __init__(self, db: AsyncSession, job: GenerationJob, only: str | None = None):
        self.db, self.job = db, job
        self.only = only  # nazwa kroku zamiast "questions" (regenerate)
        self.chunk: SourceChunk | None = None
        self.avoid: list[str] = []
        critic = job.params.get("critic")
        self.main = (job.provider, job.model)
        self.critic = (critic["provider"], critic["model"]) if critic else self.main
        self.keys: dict[str, str | None] = {}

    async def __call__(self, step, messages, schema=GenBatch, onProgress=None, round=0, critic=False):
        provider, model = self.critic if critic else self.main
        if provider not in self.keys:
            self.keys[provider] = await keyFor(self.db, self.job.userId, provider)
        try:
            res = await llm.callModel(
                provider,
                model,
                self.keys[provider],
                messages,
                self.job.params["temperature"],
                onProgress=onProgress,
                schema=schema,
            )
            attempts, failure = res.attempts, None
        except CallError as e:
            attempts, failure = e.attempts, e
        except Exception as e:
            # blad poza samym wywolaniem (np. biblioteka): tez zostawia slad
            text = redact(str(e))[:1000]
            attempts = [Attempt(status="api_error", error=text)]
            failure = CallError(text, attempts)
        name = self.only if self.only and step == "questions" else step
        rows = [self.row(a, n, name, round, provider, model) for n, a in enumerate(attempts, start=1)]
        self.db.add_all(rows)
        self.sum(rows)
        await self.db.commit()
        if failure:
            raise failure
        return res.data, rows[-1].id

    def row(self, a: Attempt, n: int, step: str, round: int, provider: str, model: str) -> GenerationCall:
        return GenerationCall(
            id=uuid.uuid4(),
            jobId=self.job.id,
            idx=self.job.calls + n - 1,
            chunkId=self.chunk.id if self.chunk else None,
            step=step,
            round=round,
            attempt=n,
            kind=a.kind,
            provider=provider,
            model=model,
            actualProvider=a.actualProvider and a.actualProvider[:60],
            promptHash=a.promptHash,
            temperature=a.temperature,
            avoid=self.avoid,
            rawText=a.rawText.replace("\x00", ""),  # Postgres nie przyjmuje znaku NUL
            status=a.status,
            error=a.error,
            tokensIn=a.tokensIn,
            tokensOut=a.tokensOut,
            tokensEstimated=a.tokensEstimated,
            costUsd=a.cost,
            durationMs=a.durationMs,
            finishReason=a.finishReason and a.finishReason[:30],
        )

    def sum(self, rows: list[GenerationCall]) -> None:
        job = self.job
        job.calls += len(rows)
        job.retries += len(rows) - 1
        job.tokensIn += sum(r.tokensIn for r in rows)
        job.tokensOut += sum(r.tokensOut for r in rows)
        job.tokensEstimated = job.tokensEstimated or any(r.tokensEstimated for r in rows if r.status == "ok")
        costs = [r.costUsd for r in rows if r.costUsd is not None]
        if costs:
            job.costUsd = round((job.costUsd or 0) + sum(costs), 6)
        last = rows[-1]
        if (last.provider, last.model) == self.main:
            job.actualProvider = last.actualProvider or job.actualProvider
        job.heartbeatAt = datetime.now(UTC)
