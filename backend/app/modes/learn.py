from app.modes.base import Issue, Mode, QuizFacts, needQuestions


# nauka solo: kazde pytanie sie nadaje (odpowiedzi sprawdza serwer)
def check(f: QuizFacts) -> list[Issue]:
    return needQuestions(f)


MODE = Mode(id="learn", ready=True, check=check)
