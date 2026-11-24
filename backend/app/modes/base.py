from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field


# krotki opis quizu, wystarczajacy do sprawdzenia zgodnosci z trybami
@dataclass
class QuizFacts:
    count: int = 0
    types: Counter = field(default_factory=Counter)  # typ pytania -> liczba
    categories: Counter = field(default_factory=Counter)  # kategoria (Jeopardy) -> liczba pytan


# czego brakuje quizowi do trybu (code = klucz tlumaczenia na froncie)
@dataclass
class Issue:
    code: str
    need: int | None = None
    have: int | None = None


# tryb gry: id, czy da sie juz w niego grac i regula zgodnosci quizu
@dataclass
class Mode:
    id: str
    ready: bool  # False = "wkrotce" (tryb jeszcze nie zrobiony)
    check: Callable[[QuizFacts], list[Issue]]
    ownerOnly: bool = False  # tylko autor quizu uruchamia tryb (np. test z linku)


def needQuestions(f: QuizFacts, n: int = 1) -> list[Issue]:
    return [] if f.count >= n else [Issue("min_questions", need=n, have=f.count)]
