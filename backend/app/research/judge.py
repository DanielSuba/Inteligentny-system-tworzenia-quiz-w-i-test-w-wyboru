import json

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.generation import llm
from app.generation.calls import keyFor
from app.generation.keys import keySourceOf
from app.generation.limits import useDaily
from app.generation.llm import CallError
from app.generation.strategies.base import prompt
from app.research.dataset import chunkTexts, controlsOf, questionsOf
from app.research.models import Experiment, JudgeEvaluation
from app.research.rubric import RUBRIC_VERSION, JudgeOut, cleanScores

JUDGE = f"{RUBRIC_VERSION}.md"
# pola pytania pokazywane oceniajacym; poziom Blooma i trudnosc podane przez model sa pominiete
SHOWN = ("question", "type", "options", "buckets", "acceptedAnswers", "explanation", "sourceQuote")


# pytanie bez informacji o pochodzeniu; opcje bez pol, ktore nie dotycza danego typu
def shown(parsed: dict) -> dict:
    out = {k: parsed.get(k) for k in SHOWN if parsed.get(k)}
    key = "bucket" if parsed.get("type") == "match" else "isCorrect"
    out["options"] = [{"text": o.get("text", ""), key: o.get(key)} for o in parsed.get("options") or []]
    return out


def judgeMessages(parsed: dict, material: str | None, topic: str) -> list[dict]:
    if material is not None:
        fidelity = "1 = it contradicts the material or cannot be answered from it."
        source = f"<material>\n{material}\n</material>"
    else:
        fidelity = "There is no material: rate how well it fits the topic and established knowledge."
        source = f"Topic: <topic>{topic}</topic>"
    question = json.dumps(shown(parsed), ensure_ascii=False, indent=1)
    text = prompt(JUDGE).substitute(fidelity=fidelity, source=source, question=question)
    return [{"role": "user", "content": text}]


# nastepna brakujaca ocena; None = wszystko ocenione, False = nieudana (ten cel jest pomijany do konca)
async def judgeNext(db: AsyncSession, redis, exp: Experiment, skipped: set) -> bool | None:
    rows = await questionsOf(db, exp)
    controls = await controlsOf(db, exp)
    targets = [("questionId", r.g.id, r.g.parsed, r.g.chunkId, r.job.params.get("topic", "")) for r in rows]
    targets += [("controlId", c.id, c.parsed, c.chunkId, c.topic) for c in controls]
    for ref in exp.judges:
        provider, model = ref["provider"], ref["model"]
        done = set(skipped)
        found = await db.execute(
            select(JudgeEvaluation.questionId, JudgeEvaluation.controlId).where(
                JudgeEvaluation.provider == provider,
                JudgeEvaluation.model == model,
                JudgeEvaluation.rubricVersion == RUBRIC_VERSION,
            )
        )
        done |= {(provider, model, q or c) for q, c in found.all()}
        for column, targetId, parsed, chunkId, topic in targets:
            if (provider, model, targetId) in done:
                continue
            if await keySourceOf(db, exp.ownerId, provider, model) == "system":
                await useDaily(redis, exp.ownerId, 1)
            texts = await chunkTexts(db, {chunkId}) if chunkId else {}
            messages = judgeMessages(parsed, texts.get(chunkId), topic)
            key = await keyFor(db, exp.ownerId, provider)
            try:
                # temperatura 0: ocena ma byc jak najbardziej powtarzalna
                res = await llm.callModel(provider, model, key, messages, 0.0, schema=JudgeOut)
            except CallError:
                skipped.add((provider, model, targetId))
                return False
            last = res.attempts[-1]
            costs = [a.cost for a in res.attempts if a.cost is not None]
            db.add(
                JudgeEvaluation(
                    **{column: targetId},
                    provider=provider,
                    model=model,
                    actualProvider=last.actualProvider,
                    rubricVersion=RUBRIC_VERSION,
                    promptHash=last.promptHash,
                    scores=cleanScores(res.data, parsed.get("type", "")),
                    rationale=res.data.rationale,
                    rawText=last.rawText.replace("\x00", ""),
                    tokensIn=sum(a.tokensIn for a in res.attempts),
                    tokensOut=sum(a.tokensOut for a in res.attempts),
                    costUsd=sum(costs) if costs else None,
                    durationMs=sum(a.durationMs for a in res.attempts),
                    retries=len(res.attempts) - 1,
                )
            )
            await db.commit()
            return True
    return None
