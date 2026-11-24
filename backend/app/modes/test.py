from app.modes.base import Issue, Mode, QuizFacts, needQuestions

# test z linku: przy mniej niz 5 pytaniach wynik calkowity nie dzieli uczestnikow na grupy
MIN_QUESTIONS = 5


def check(f: QuizFacts) -> list[Issue]:
    return needQuestions(f, MIN_QUESTIONS)


# test tworzy tylko autor quizu; uczestnicy wchodza przez osobny link /test/<token>
MODE = Mode(id="test", ready=True, check=check, ownerOnly=True)
