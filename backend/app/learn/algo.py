import math
import random
from dataclasses import dataclass
from datetime import datetime

# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@ Stale algorytmu @@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@

# ustawienia ucznia: liczba pudelek i szansa powrotu pytania z wyzszego pudelka
BOXES = 5
CHANCE = 0.5
MIN_BOXES, MAX_BOXES = 2, 10
MIN_CHANCE, MAX_CHANCE = 0.1, 0.9
# waga pudelka 1; kazde kolejne pudelko: waga * szansa (5 pudelek, 50% -> 16/8/4/2/1)
TOP = 16
# pytanie niewidziane: 1,5 x pudelko 1, zeby nowe pytania szybko weszly do nauki
UNSEEN = 1.5 * TOP
# ile ostatnich pytan nie wraca od razu
NO_REPEAT = 5


# ustawienia jednej nauki
@dataclass(frozen=True)
class Setup:
    boxes: int = BOXES
    chance: float = CHANCE


# stan jednego pytania widziany przez algorytm
@dataclass
class Card:
    id: object
    box: int | None = None  # None = jeszcze niewidziane
    lastSeen: datetime | None = None


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@ Leitner @@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


# dobra odpowiedz: pudelko wyzej (max ostatnie); zla: z powrotem do 1
def nextBox(box: int | None, correct: bool, boxes: int = BOXES) -> int:
    if not correct:
        return 1
    return min(boxes, (box or 0) + 1)


# opanowane: dwa najwyzsze pudelka (przy 2-3 pudelkach tylko najwyzsze)
def masteredFrom(boxes: int) -> int:
    return boxes - 1 if boxes >= 4 else boxes


# waga bazowa pudelka: TOP * szansa^(pudelko - 1)
def baseWeight(box: int, chance: float = CHANCE) -> float:
    return TOP * chance ** (box - 1)


# im dawniej widziane, tym wieksza waga (log, zeby nie rosla bez konca)
def timeFactor(lastSeen: datetime, now: datetime) -> float:
    hours = max(0.0, (now - lastSeen).total_seconds() / 3600)
    return 1 + math.log1p(hours)


# waga losowania: w = TOP * szansa^(box-1) * timeFactor
def weight(card: Card, now: datetime, setup: Setup = Setup()) -> float:
    if card.box is None or card.lastSeen is None:
        return UNSEEN
    box = min(card.box, setup.boxes)
    return baseWeight(box, setup.chance) * timeFactor(card.lastSeen, now)


# losuje nastepne pytanie z wagami, bez ostatnich NO_REPEAT pokazanych
def pick(
    cards: list[Card], recent: list, now: datetime, rng: random.Random | None = None, setup: Setup = Setup()
) -> Card | None:
    if not cards:
        return None
    rng = rng or random.Random()
    # przy malym quizie okno musi zostawic co najmniej jedno pytanie
    window = min(NO_REPEAT, len(cards) - 1)
    blocked = set(recent[-window:]) if window > 0 else set()
    pool = [c for c in cards if c.id not in blocked] or cards
    weights = [weight(c, now, setup) for c in pool]
    return rng.choices(pool, weights=weights, k=1)[0]


# dopisuje pytanie do historii, trzyma tylko tyle, ile potrzeba
def remember(recent: list, cardId) -> list:
    return [*[r for r in recent if r != cardId], cardId][-NO_REPEAT:]
