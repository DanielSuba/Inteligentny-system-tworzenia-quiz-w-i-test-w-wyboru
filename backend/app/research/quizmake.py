import random
from collections import defaultdict

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.generation import checks
from app.quizzes import service as quizzes
from app.quizzes.schemas import QuizIn
from app.research.controls import clean
from app.research.dataset import questionsOf
from app.research.models import Experiment
from app.research.schemas import QuizFromIn, QuizFromOut

MIN_QUESTIONS = 5  # tyle wymaga test z linku


# quiz testowy (RQ6): pytania z jednego zrodla, po rowno z kazdej konfiguracji, w losowej kolejnosci.
# Uczestnik nie widzi modelu; generated_question_id laczy odpowiedzi graczy z ocenami pytania
async def makeQuiz(db: AsyncSession, user: User, exp: Experiment, data: QuizFromIn) -> QuizFromOut:
    source = next((s for s in exp.config["sources"] if s["key"] == data.sourceKey), None)
    if not source:
        raise HTTPException(422, "unknown_source")
    rng = random.Random()
    rows = [r for r in await questionsOf(db, exp) if r.source["key"] == data.sourceKey and clean(r)]
    rng.shuffle(rows)
    # najpierw pytania z proby ocenianej przez czlowieka: maja komplet danych
    sampled = set(exp.sample)
    rows.sort(key=lambda r: str(r.g.id) not in sampled)
    groups = defaultdict(list)
    for r in rows:
        groups[(r.job.provider, r.job.model, r.job.strategy)].append(r)
    order = list(groups.values())
    rng.shuffle(order)

    picked, known = [], []
    while len(picked) < data.count and any(order):
        for g in order:
            # rozne modele pytaja czesto o to samo: powtorki pomijamy
            while g and checks.findDuplicate(g[0].g.parsed["question"], None, known):
                g.pop(0)
            if g and len(picked) < data.count:
                r = g.pop(0)
                known.append((r.g.parsed["question"], None))
                picked.append((r.g.id, r.job.id, r.g.chunkId, dict(r.g.parsed)))
    if len(picked) < MIN_QUESTIONS:
        raise HTTPException(409, "not_enough_questions")
    rng.shuffle(picked)

    quiz = await quizzes.createQuiz(db, user, QuizIn(title=data.title, language=source["language"]))
    quizId = quiz.id
    for gid, jobId, chunkId, parsed in picked:
        q = await quizzes.addQuestion(db, user, quizId, checks.toQuestionIn(parsed)[0])
        q.origin, q.generationJobId, q.sourceChunkId = "ai", jobId, chunkId
        q.generatedQuestionId, q.sourceQuote = gid, parsed.get("sourceQuote") or None
        await db.commit()
    return QuizFromOut(quizId=quizId, questions=len(picked))
