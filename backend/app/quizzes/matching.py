from dataclasses import dataclass, field

# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@ Ocena dopasowania @@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@

# blad = element w zlym wiadrze, pulapka w wiadrze albo poprawny element zostawiony z boku
# scoring: all (wszystko albo nic), penalty (kara % za kazdy blad), perItem (ulamek dobrze ulozonych)
# zaliczone (nauka, test z linku, seria w grze) we wszystkich trybach: bledow <= maxErrors

SCORINGS = ("all", "penalty", "perItem")
MAX_BUCKETS = 6
MAX_ITEMS = 16


@dataclass
class MatchResult:
    correct: bool
    fraction: float  # czesc punktow (0..1)
    errors: int
    wrong: list[str] = field(default_factory=list)  # id elementow ulozonych zle


# items: [(id, wiadro albo None)], placed: {id: wiadro} (brak = z boku)
def gradeMatch(
    items: list[tuple[str, int | None]],
    placed: dict[str, int],
    scoring: str = "all",
    maxErrors: int = 0,
    penalty: int = 25,
) -> MatchResult:
    wrong = [i for i, bucket in items if placed.get(i) != bucket]
    errors, total = len(wrong), max(1, len(items))
    ok = errors <= maxErrors
    if scoring == "penalty":
        fraction = max(0.0, 1 - errors * penalty / 100)
    elif scoring == "perItem":
        fraction = (total - errors) / total
    else:
        fraction = 1.0 if ok else 0.0
    return MatchResult(correct=ok, fraction=round(fraction, 4), errors=errors, wrong=wrong)


# odpowiedz z klienta -> {id: wiadro}; zle numery wiader i obce id odrzucone
def cleanPlaced(placed: dict, ids: set[str], buckets: int) -> dict[str, int]:
    out = {}
    for k, v in (placed or {}).items():
        if str(k) in ids and isinstance(v, int) and 0 <= v < buckets:
            out[str(k)] = v
    return out
