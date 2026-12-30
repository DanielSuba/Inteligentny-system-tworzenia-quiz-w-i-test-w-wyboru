from collections import defaultdict

from sqlalchemy.ext.asyncio import AsyncSession

from app.generation.models import GenerationJob
from app.research.dataset import Row, callsOf, controlEvaluations, dataset, runsOf
from app.research.models import Experiment
from app.research.rubric import CRITERIA, SCALES, detected
from app.research.schemas import Agreement, JudgeQuality, ResultRow, ResultsOut
from app.research.stats import kappa, mean

BLOOM = ["remember", "understand", "apply", "analyze", "evaluate", "create"]
OWN_STEPS = ("questions", "concepts", "revise")  # bez krytyka: to moze byc inny model
AVERAGED = (*SCALES, "unambiguous")  # poziomu Blooma nie da sie usrednic


# koszt zadan; model lokalny = 0, brak ceny u dostawcy = nieznany
def costOf(jobs: list[GenerationJob]) -> float | None:
    if any(j.costUsd is None and j.provider != "lmstudio" for j in jobs):
        return None
    return round(sum(j.costUsd or 0 for j in jobs), 6)


# jeden wiersz tabeli wynikow: grupa pytan i zadan, z ktorych pochodza
def resultRow(rows: list[Row], jobs: list[GenerationJob], first: list[bool], byMode: bool) -> ResultRow:
    n, job = len(rows), jobs[0]
    share = lambda values: round(sum(values) / n, 4) if n else 0.0  # noqa: E731
    evals = [e.scores for r in rows for e in r.judge.values()]
    human = [r.human[1] for r in rows if 1 in r.human]
    grounded = [r.g.grounded for r in rows if r.g.grounded is not None]
    return ResultRow(
        label=job.sourceMode if byMode else f"{job.model} · {job.strategy}",
        model=None if byMode else job.model,
        strategy=None if byMode else job.strategy,
        questions=n,
        firstTry=mean(first),
        valid=share([not r.g.validationErrors for r in rows]),
        grounded=mean(grounded),
        duplicates=share([r.g.duplicateOf is not None for r in rows]),
        judge={c: mean(s.get(c) for s in evals) for c in AVERAGED},
        judged=sum(bool(r.judge) for r in rows),
        human={c: mean(h.scores.get(c) for h in human) for c in AVERAGED},
        rated=len(human),
        acceptUnchanged=mean(h.decision == "accept" for h in human),
        costUsd=costOf(jobs),
        msPerQuestion=round(sum(j.durationMs for j in jobs) / n, 1) if n else None,
    )


# zgodnosc dwoch ocen tych samych pytan, osobno dla kazdego kryterium
def agreement(pairs: list[tuple[dict, dict]]) -> list[Agreement]:
    out = []
    for c in CRITERIA:
        both = [(a[c], b[c]) for a, b in pairs if a.get(c) is not None and b.get(c) is not None]
        left, right = [a for a, _ in both], [b for _, b in both]
        if c in SCALES:
            k = kappa(left, right, [1, 2, 3, 4, 5], "quadratic")
        else:
            k = kappa(left, right, BLOOM if c == "bloom" else [False, True])
        out.append(Agreement(criterion=c, n=len(both), kappa=k))
    return out


async def results(db: AsyncSession, exp: Experiment) -> ResultsOut:
    rows = await dataset(db, exp)
    jobs = [(r, j) for r, j in await runsOf(db, exp) if j.status in ("done", "error")]
    # pierwsza proba kazdego kroku generatora: czy od razu byl poprawny JSON (bledy dostawcy pominiete)
    first = defaultdict(list)
    for run, job, c in await callsOf(db, exp):
        if not run.superseded and c.step in OWN_STEPS and c.attempt == 1 and c.status != "api_error":
            first[job.id].append(c.status == "ok")

    # tabela wynikow: osobno kazda konfiguracja albo material kontra temat
    def table(byMode: bool) -> list[ResultRow]:
        groups = defaultdict(list)
        for _, j in jobs:
            groups[j.sourceMode if byMode else (j.provider, j.model, j.strategy)].append(j)
        out = []
        for group in groups.values():
            ids = {j.id for j in group}
            mine = [r for r in rows if r.job.id in ids]
            out.append(resultRow(mine, group, [ok for i in ids for ok in first[i]], byMode))
        return out

    caught = defaultdict(list)
    for c, e in await controlEvaluations(db, exp):
        caught[(e.provider, e.model)].append((c.errorType, detected(c.errorType, e.scores)))
    judges = []
    for ref in exp.judges:
        key = (ref["provider"], ref["model"])
        byType: dict[str, list[int]] = {}
        for kind, ok in caught[key]:
            cell = byType.setdefault(kind, [0, 0])
            cell[0], cell[1] = cell[0] + ok, cell[1] + 1
        pairs = [(r.human[1].scores, r.judge[key].scores) for r in rows if 1 in r.human and key in r.judge]
        judges.append(
            JudgeQuality(
                judge=ref["model"],
                detected=sum(ok for _, ok in caught[key]),
                controls=len(caught[key]),
                byType=byType,
                agreement=agreement(pairs),
            )
        )
    again = [(r.human[1].scores, r.human[2].scores) for r in rows if 1 in r.human and 2 in r.human]
    return ResultsOut(
        byConfig=table(False),
        byMode=table(True),
        judges=judges,
        selfAgreement=agreement(again),
    )
