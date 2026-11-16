from app.modes.base import Issue, Mode, QuizFacts, needQuestions


# Kahoot (wstepnie, do doprecyzowania w etapie 7): pytania wyboru i prawda/falsz,
# otwarte jako "wpisz odpowiedz"; brak limitu czasu = limit domyslny
def check(f: QuizFacts) -> list[Issue]:
    return needQuestions(f)


MODE = Mode(id="kahoot", ready=False, check=check)
