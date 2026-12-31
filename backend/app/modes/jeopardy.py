from app.modes.base import Issue, Mode, QuizFacts, needQuestions

# gra na jedno pytanie nie ma sensu; plansze uklada host przed gra (app/game/jeopardy/layout.py)
MIN_QUESTIONS = 2


def check(f: QuizFacts) -> list[Issue]:
    return needQuestions(f, MIN_QUESTIONS)


MODE = Mode(id="jeopardy", ready=True, check=check)
