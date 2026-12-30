import csv
import io
import json

from sqlalchemy.ext.asyncio import AsyncSession

from app.generation.checks import COPIED
from app.research.dataset import callsOf, controlEvaluations, dataset
from app.research.models import Experiment
from app.research.rubric import CRITERIA, detected


# wiersze (slowniki o tych samych polach) -> CSV; bool jako 0/1, brak jako puste pole
def toCsv(rows: list[dict], columns: list[str]) -> str:
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=columns, restval="")
    w.writeheader()
    for r in rows:
        w.writerow({k: int(v) if isinstance(v, bool) else "" if v is None else v for k, v in r.items()})
    return out.getvalue()


def scoreColumns(prefix: str, scores: dict | None) -> dict:
    return {f"{prefix}_{snake(c)}": (scores or {}).get(c) for c in CRITERIA}


def snake(name: str) -> str:
    return "source_fidelity" if name == "sourceFidelity" else name


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@ Jeden wiersz = pytanie @@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


async def questionsCsv(db: AsyncSession, exp: Experiment) -> str:
    rows = await dataset(db, exp)
    perJob: dict = {}
    for r in rows:
        perJob[r.job.id] = perJob.get(r.job.id, 0) + 1
    out = []
    for r in rows:
        g, job, p = r.g, r.job, r.g.parsed
        critic = job.params.get("critic") or {}
        line = {
            "experiment_id": exp.id,
            "generation_job_id": job.id,
            "generated_question_id": g.id,
            "generation_call_id": g.callId,
            "provider": job.provider,
            "model": job.model,
            "actual_provider": job.actualProvider,
            "strategy": job.strategy,
            "critic_model": critic.get("model"),
            "prompt_version": job.promptVersion,
            "prompt_hash": job.promptHash,
            "temperature": job.params.get("temperature"),
            "repetition": r.run.repetition,
            "source_key": r.source["key"],
            "source_mode": job.sourceMode,
            "source_name": r.source["name"],
            "language": r.source["language"],
            "source_chunk_id": g.chunkId,
            "idx": g.idx,
            "question_type": p.get("type"),
            "question_text": p.get("question"),
            "parsed": json.dumps(p, ensure_ascii=False),
            "bloom_claimed": p.get("bloomLevel"),
            "valid": not g.validationErrors,
            "validation_errors": "; ".join(g.validationErrors),
            "copied_example": COPIED in g.validationErrors,
            "grounded": g.grounded,
            "grounding_score": g.groundingScore,
            "duplicate": g.duplicateOf is not None,
            "job_questions": perJob[job.id],
            "job_calls": job.calls,
            "job_retries": job.retries,
            "job_tokens_in": job.tokensIn,
            "job_tokens_out": job.tokensOut,
            "job_tokens_estimated": job.tokensEstimated,
            "job_cost_usd": 0.0 if job.provider == "lmstudio" else job.costUsd,
            "job_duration_ms": job.durationMs,
            "generated_at": job.createdAt.isoformat(),
        }
        for n, ref in enumerate((exp.judges + [None, None])[:2], start=1):
            e = r.judge.get((ref["provider"], ref["model"])) if ref else None
            line[f"judge{n}_model"] = ref["model"] if ref else None
            line |= scoreColumns(f"judge{n}", e.scores if e else None)
            line[f"judge{n}_rationale"] = e.rationale if e else None
        for n, prefix in ((1, "human"), (2, "human2")):
            h = r.human.get(n)
            line |= scoreColumns(prefix, h.scores if h else None)
            line[f"{prefix}_decision"] = h.decision if h else None
            line[f"{prefix}_ms"] = h.durationMs if h else None
        line["quiz_question_ids"] = " ".join(r.quizQuestionIds)
        out.append(line)
    return toCsv(out, list(out[0]) if out else ["experiment_id"])


# $$$$$$$$$$$ Wywolania modelu $$$$$$$$$$$

CALL_FIELDS = {
    "call_id": "id",
    "call_idx": "idx",
    "step": "step",
    "round": "round",
    "attempt": "attempt",
    "kind": "kind",
    "provider": "provider",
    "model": "model",
    "actual_provider": "actualProvider",
    "prompt_hash": "promptHash",
    "temperature": "temperature",
    "source_chunk_id": "chunkId",
    "status": "status",
    "error": "error",
    "finish_reason": "finishReason",
    "tokens_in": "tokensIn",
    "tokens_out": "tokensOut",
    "tokens_estimated": "tokensEstimated",
    "cost_usd": "costUsd",
    "duration_ms": "durationMs",
    "raw_text": "rawText",
}


async def callsCsv(db: AsyncSession, exp: Experiment) -> str:
    out = []
    for run, job, c in await callsOf(db, exp):
        head = {
            "generation_job_id": job.id,
            "job_model": job.model,
            "strategy": job.strategy,
            "source_key": run.sourceKey,
            "repetition": run.repetition,
            "superseded": run.superseded,
            "created_at": c.createdAt.isoformat(),
        }
        out.append({**head, **{k: getattr(c, f) for k, f in CALL_FIELDS.items()}})
    return toCsv(out, list(out[0]) if out else ["generation_job_id"])


# %%%%%%%%%%% Zestaw kontrolny %%%%%%%%%%%


async def controlsCsv(db: AsyncSession, exp: Experiment) -> str:
    out = []
    for c, e in await controlEvaluations(db, exp):
        line = {
            "control_id": c.id,
            "error_type": c.errorType,
            "question_text": c.parsed.get("question"),
            "judge_model": e.model,
            "detected": detected(c.errorType, e.scores),
        }
        out.append({**line, **scoreColumns("judge", e.scores), "rationale": e.rationale})
    return toCsv(out, list(out[0]) if out else ["control_id"])
