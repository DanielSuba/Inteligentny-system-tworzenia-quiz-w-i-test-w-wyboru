from app.modes.base import Issue, Mode, QuizFacts, needQuestions


# Kahoot: kazde pytanie sie nadaje (otwarte jako "wpisz odpowiedz", ocena auto albo przez hosta);
# brak limitu czasu w pytaniu = limit z ustawien gry
def check(f: QuizFacts) -> list[Issue]:
    return needQuestions(f)


MODE = Mode(id="kahoot", ready=True, check=check)
