from app.modes.base import Issue, Mode, QuizFacts

# plansza: co najmniej tyle kategorii, kazda z co najmniej tyloma pytaniami (wstepnie, etap 8)
MIN_CATEGORIES = 2
MIN_PER_CATEGORY = 2


def check(f: QuizFacts) -> list[Issue]:
    full = sum(1 for n in f.categories.values() if n >= MIN_PER_CATEGORY)
    if full >= MIN_CATEGORIES:
        return []
    return [Issue("jeopardy_categories", need=MIN_CATEGORIES, have=full)]


MODE = Mode(id="jeopardy", ready=False, check=check)
