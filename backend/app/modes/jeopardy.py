from app.modes.base import Issue, Mode, QuizFacts, needQuestions

# plansza ma co najmniej 2 kategorie; uklada ja host przed gra (app/game/jeopardy/layout.py)
MIN_QUESTIONS = 2


def check(f: QuizFacts) -> list[Issue]:
    return needQuestions(f, MIN_QUESTIONS)


MODE = Mode(id="jeopardy", ready=True, check=check)
