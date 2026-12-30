from dataclasses import dataclass

import litellm

from app.ai.registry import registry
from app.generation.llm import PREFIX
from app.generation.strategies import STRATEGIES

SYSTEM_TOKENS = 900  # instrukcja i przyklady w kazdym wywolaniu
QUESTION_TOKENS = 180  # jedno pytanie w odpowiedzi
CONCEPT_TOKENS = 45
REVIEW_TOKENS = 60


# szacunek jednej porcji: tokeny modelu generujacego i (osobno) krytyka
@dataclass
class Tokens:
    tin: int = 0
    tout: int = 0
    criticIn: int = 0
    criticOut: int = 0

    def __add__(self, o: "Tokens") -> "Tokens":
        return Tokens(
            self.tin + o.tin, self.tout + o.tout, self.criticIn + o.criticIn, self.criticOut + o.criticOut
        )


# porcja size pytan ze zrodla o danej liczbie tokenow; krytyk: najgorszy przypadek (wszystkie rundy)
def portion(strategy: str, size: int, sourceTokens: int, rounds: int = 1) -> Tokens:
    out = size * QUESTION_TOKENS
    t = Tokens(SYSTEM_TOKENS + sourceTokens, out)
    if strategy == "two_step":
        points = size * CONCEPT_TOKENS
        t += Tokens(200 + sourceTokens + points, points)
    if strategy == "critic":
        for _ in range(rounds):
            t += Tokens(
                SYSTEM_TOKENS + sourceTokens + out, out // 2, 400 + sourceTokens + out, size * REVIEW_TOKENS
            )
    return t


# ile wywolan modelu zrobi zadanie (tyle zuzyje z limitu dziennego)
def callsFor(strategy: str, portions: int, rounds: int = 1) -> int:
    return portions * STRATEGIES[strategy].callsPer(rounds)


# ceny za 1M tokenow (wejscie, wyjscie): z models.yaml, a gdy ich tam nie ma, z cennika LiteLLM
def priceOf(provider: str, model: str) -> tuple[float, float] | None:
    if provider == "lmstudio":
        return 0.0, 0.0
    m = next((m for m in registry() if m["provider"] == provider and m["id"] == model), None)
    if m and m.get("priceIn") is not None and m.get("priceOut") is not None:
        return m["priceIn"], m["priceOut"]
    known = litellm.model_cost.get(f"{PREFIX[provider]}/{model}") or litellm.model_cost.get(model) or {}
    tin, tout = known.get("input_cost_per_token"), known.get("output_cost_per_token")
    return (tin * 1_000_000, tout * 1_000_000) if tin is not None and tout is not None else None


def costFor(provider: str, model: str, tin: int, tout: int) -> float | None:
    price = priceOf(provider, model)
    return (tin * price[0] + tout * price[1]) / 1_000_000 if price else None


# koszt porcji: generator + krytyk (None, gdy ktorejs ceny nie znamy)
def costOfTokens(t: Tokens, main: tuple[str, str], critic: tuple[str, str]) -> float | None:
    a = costFor(*main, t.tin, t.tout)
    b = costFor(*critic, t.criticIn, t.criticOut) if t.criticIn else 0.0
    return None if a is None or b is None else a + b
