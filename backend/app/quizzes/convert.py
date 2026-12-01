from app.auth.models import User
from app.common.storage import Storage
from app.media.service import toOut as mediaOut
from app.modes.base import QuizFacts
from app.modes.registry import factsOf, statusOf
from app.quizzes.models import Question, Quiz
from app.quizzes.schemas import (
    OptionOut,
    PlayerOption,
    PlayerQuestionOut,
    QuestionOut,
    QuizDetail,
    QuizOut,
)


# zamiana modeli z bazy na odpowiedzi API
def questionOut(q: Question, store: Storage) -> QuestionOut:
    oa = q.openAnswer
    return QuestionOut(
        id=q.id,
        position=q.position,
        type=q.type,
        text=q.text,
        explanation=q.explanation,
        difficulty=q.difficulty,
        timeLimitS=q.timeLimitS,
        points=q.points,
        category=q.category,
        origin=q.origin,
        sourceQuote=q.sourceQuote,
        media=mediaOut(q.media, store) if q.media else None,
        options=[OptionOut(id=o.id, text=o.text, isCorrect=o.isCorrect, bucket=o.bucket) for o in q.options],
        accepted=oa.accepted if oa else [],
        fuzzyThreshold=oa.fuzzyThreshold if oa else 85,
        caseSensitive=oa.caseSensitive if oa else False,
        ignoreAccents=oa.ignoreAccents if oa else True,
        buckets=q.matchBuckets or [],
        matchScoring=q.matchScoring or "all",
        maxErrors=q.matchMaxErrors or 0,
        penalty=q.matchPenalty or 25,
    )


# pytanie bez poprawnych odpowiedzi, tolerancji, wyjasnienia i cytatu (podglad, gry, quizy cudze)
def playerQuestionOut(q: Question, store: Storage) -> PlayerQuestionOut:
    return PlayerQuestionOut(
        id=q.id,
        position=q.position,
        type=q.type,
        text=q.text,
        difficulty=q.difficulty,
        timeLimitS=q.timeLimitS,
        points=q.points,
        category=q.category,
        media=mediaOut(q.media, store) if q.media else None,
        options=[PlayerOption(id=o.id, text=o.text) for o in q.options],
        buckets=q.matchBuckets or [],
    )


def quizOut(quiz: Quiz, user: User | None, author: str, facts: QuizFacts, store: Storage) -> QuizOut:
    owner = user is not None and user.id == quiz.ownerId
    return QuizOut(
        id=quiz.id,
        title=quiz.title,
        description=quiz.description,
        language=quiz.language,
        visibility=quiz.visibility,
        tags=quiz.tags,
        shareToken=quiz.shareToken if owner else None,
        cover=mediaOut(quiz.cover, store) if quiz.cover else None,
        isOwner=owner,
        authorName=author,
        questionCount=facts.count,
        isDraft=quiz.isDraft,
        modes=statusOf(facts, quiz.disabledModes or []),
        createdAt=quiz.createdAt,
        updatedAt=quiz.updatedAt,
    )


def quizDetail(quiz: Quiz, user: User | None, author: str, store: Storage) -> QuizDetail:
    base = quizOut(quiz, user, author, factsOf(quiz.questions), store)
    # pelne pytania tylko dla wlasciciela; reszta nie widzi poprawnych odpowiedzi w API
    toOut = questionOut if base.isOwner else playerQuestionOut
    return QuizDetail(**base.model_dump(), questions=[toOut(q, store) for q in quiz.questions])
