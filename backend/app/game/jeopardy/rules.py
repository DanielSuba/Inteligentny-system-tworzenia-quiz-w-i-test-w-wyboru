from dataclasses import dataclass


# odpowiedz do oceny: correct=None oznacza brak odpowiedzi (nic nie traci)
@dataclass
class Entry:
    playerId: str
    correct: bool | None
    ms: int = 0


# kolejnosc reszty: w kole od glownego albo wedlug czasu ostatniej zmiany odpowiedzi
def restOrder(order: list[str], mainId: str, entries: dict[str, Entry], stealOrder: str) -> list[str]:
    at = order.index(mainId) if mainId in order else -1
    circle = [p for p in order[at + 1 :] + order[: max(at, 0)] if p in entries and p != mainId]
    if stealOrder == "fastest":
        circle.sort(key=lambda p: entries[p].ms)
    return circle


def penalty(value: int, pct: int) -> int:
    return round(value * pct / 100)


# kara wybrana recznie przez hosta: przy wylaczonych karach pelna wartosc pytania
def handPenalty(value: int, pct: int) -> int:
    return penalty(value, pct) or value


# punkty za pytanie: glowny dobrze = tylko on; glowny zle = kara, potem reszta po kolei
# az do pierwszej dobrej odpowiedzi (zli przed nia dostaja kare, dalsi nic)
def award(
    value: int, pct: int, stealOrder: str, order: list[str], mainId: str, entries: dict[str, Entry]
) -> dict[str, int]:
    out = {p: 0 for p in entries}
    main = entries.get(mainId)
    if main and main.correct:
        out[mainId] = value
        return out
    if main and main.correct is False:
        out[mainId] = -penalty(value, pct)
    for p in restOrder(order, mainId, entries, stealOrder):
        if entries[p].correct:
            out[p] = value
            break
        if entries[p].correct is False:
            out[p] = -penalty(value, pct)
    return out
