from typing import Literal

from pydantic import BaseModel, Field

ChoiceType = Literal["single", "multi", "true_false", "open"]
QType = Literal["single", "multi", "true_false", "open", "match"]
Bloom = Literal["remember", "understand", "apply", "analyze", "evaluate", "create"]

# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@ Odpowiedz modelu (schemat) @@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# schemat celowo luzny: zasady typow pytan sprawdzamy osobno i zapisujemy jako bledy walidacji


class GenOption(BaseModel):
    text: str
    isCorrect: bool


class GenQuestion(BaseModel):
    question: str = Field(description="Tresc pytania")
    type: ChoiceType
    options: list[GenOption] = Field(default_factory=list, description="Puste dla type=open")
    acceptedAnswers: list[str] = Field(default_factory=list, description="Tylko dla type=open")
    explanation: str = Field(default="", description="Krotkie wyjasnienie poprawnej odpowiedzi")
    sourceQuote: str = Field(
        default="", description="Doslowny cytat z materialu, na ktorym opiera sie pytanie"
    )
    difficulty: int = Field(default=2, ge=1, le=3)
    bloomLevel: Bloom = "remember"
    topic: str = ""


class GenBatch(BaseModel):
    questions: list[GenQuestion]


# $$$$$$$$$$$$$$ Dopasowanie $$$$$$$$$$$$$
# osobny schemat, zeby nie komplikowac odpowiedzi, gdy nikt nie prosi o dopasowanie


class MatchOption(GenOption):
    isCorrect: bool = False
    bucket: str = Field(default="", description="Tylko type=match: nazwa grupy; puste = nie pasuje nigdzie")


class MatchQuestion(GenQuestion):
    type: QType
    buckets: list[str] = Field(default_factory=list, description="Tylko type=match: nazwy grup")
    options: list[MatchOption] = Field(default_factory=list, description="Puste dla type=open")


class MatchBatch(BaseModel):
    questions: list[MatchQuestion]


def batchSchema(types: list[str]) -> type[BaseModel]:
    return MatchBatch if "match" in types else GenBatch


# %%%%%%%% Kroki posrednie strategii %%%%%%%%


# strategia dwuetapowa, krok 1: pojecia, do ktorych powstana pytania
class Concept(BaseModel):
    name: str
    fact: str


class Concepts(BaseModel):
    concepts: list[Concept]


# generator-krytyk: opinia o jednym pytaniu (index od 1)
class Review(BaseModel):
    index: int
    ok: bool
    problems: str = ""


class Reviews(BaseModel):
    reviews: list[Review]
