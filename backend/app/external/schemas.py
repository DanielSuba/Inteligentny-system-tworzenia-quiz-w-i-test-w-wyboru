import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator

from app.generation.outputs import QType
from app.media.schemas import Kind

VERSION = 1  # wersja formatu pliku (schemaVersion)
MAX_QUESTIONS = 100
MAX_TEXT = 1_000_000  # znakow w pliku
BLOOM = {"remember", "understand", "apply", "analyze", "evaluate", "create"}


def text(max: int, min: int = 0):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=min, max_length=max)]


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@ Plik JSON @@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# te same nazwy pol co w odpowiedzi modelu przy generowaniu (app/generation/outputs.py);
# reguly typow pytan (np. liczba poprawnych) sprawdza potem recenzja


# null w pliku znaczy to samo co brak pola
class Loose(BaseModel):
    @model_validator(mode="before")
    @classmethod
    def dropNulls(cls, v):
        return {k: x for k, x in v.items() if x is not None} if isinstance(v, dict) else v


class FileOption(Loose):
    text: text(200, 1)
    isCorrect: bool = False
    bucket: text(100) = Field(default="", description="match only: group name, empty = fits no group")


# sekundy jako liczba albo "1:05"; zly zapis = bez fragmentu (nie psuje pytania)
def seconds(v) -> int | None:
    try:
        if isinstance(v, str) and ":" in v:
            total = 0
            for part in v.split(":"):
                total = total * 60 + int(part)
            v = total
        v = int(float(v))
    except (TypeError, ValueError, OverflowError):
        return None
    return v if 0 <= v <= 86400 else None


# link do obrazu, dzwieku albo wideo; czy dziala, sprawdza import (app/media/linkcheck.py)
class FileMedia(Loose):
    kind: Kind
    url: text(2000, 1)
    startS: int | None = Field(default=None, description="audio and video: first second to play")
    endS: int | None = Field(default=None, description="audio and video: last second to play")

    @field_validator("startS", "endS", mode="before")
    @classmethod
    def toSeconds(cls, v):
        return seconds(v)

    @model_validator(mode="after")
    def checkRange(self):
        if self.kind == "image":
            self.startS = self.endS = None
        elif self.endS is not None and self.endS <= (self.startS or 0):
            self.endS = None
        return self


class FileQuestion(Loose):
    question: text(500, 1)
    type: QType
    options: list[FileOption] = Field(default_factory=list, max_length=16, description="empty for open")
    acceptedAnswers: list[text(200)] = Field(default_factory=list, max_length=20, description="open only")
    buckets: list[text(100)] = Field(default_factory=list, max_length=6, description="match only")
    explanation: text(1000) = ""
    sourceQuote: text(2000) = ""
    difficulty: int = Field(default=2, ge=1, le=3)
    bloomLevel: str = ""
    category: text(50) = ""
    media: FileMedia | None = None

    # nieznany poziom Blooma nie psuje pytania
    @field_validator("bloomLevel")
    @classmethod
    def knownBloom(cls, v: str) -> str:
        v = v.strip().lower()
        return v if v in BLOOM else ""


class QuestionFile(Loose):
    schemaVersion: Literal[1] = VERSION
    questions: list[FileQuestion] = Field(min_length=1, max_length=MAX_QUESTIONS)


# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$
# $$$$$$$$$$$$$$$$$ API $$$$$$$$$$$$$$$$$$$
# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$


class PromptIn(BaseModel):
    mode: Literal["material", "topic"]
    documentIds: list[uuid.UUID] = Field(default_factory=list, max_length=20)
    topic: str = Field(default="", max_length=300)
    focus: str = Field(default="", max_length=300)
    categories: str = Field(default="", max_length=300)  # np. kategorie na plansze Jeopardy
    count: int = Field(default=10, ge=1, le=60)
    types: list[QType] = Field(default_factory=lambda: ["single"], min_length=1)
    difficulty: int = Field(default=0, ge=0, le=3)
    media: list[Kind] = Field(default_factory=list, max_length=3)  # o jakie linki poprosic czat
    language: Literal["pl", "en"] = "pl"

    @model_validator(mode="after")
    def checkSource(self):
        if self.mode == "material" and not self.documentIds:
            raise ValueError("tryb z materialu wymaga co najmniej jednego materialu")
        if self.mode == "topic" and not self.topic.strip():
            raise ValueError("tryb z tematu wymaga tematu")
        return self


class PromptOut(BaseModel):
    prompt: str
    tokens: int
    # material za dlugi na jeden prompt: ile fragmentow wybrano z ilu (0 = caly tekst albo sam temat)
    usedChunks: int = 0
    totalChunks: int = 0


class ImportIn(BaseModel):
    quizId: uuid.UUID
    text: str
    model: str = Field(default="", max_length=120)  # nazwa czatu albo modelu wpisana przez uzytkownika
    documentIds: list[uuid.UUID] = Field(default_factory=list, max_length=20)  # do sprawdzenia cytatow
    topic: str = Field(default="", max_length=300)


# blad w pliku: numer pytania od 1 (null = caly plik), pole, kod tlumaczony na froncie
class FileError(BaseModel):
    question: int | None = None
    field: str = ""
    code: Literal[
        "json", "noQuestions", "version", "missing", "empty", "tooLong", "tooMany", "badValue", "badType"
    ]
    info: str = ""  # limit, dozwolone wartosci albo miejsce bledu


class ImportFailed(BaseModel):
    detail: Literal["import_invalid"] = "import_invalid"
    errors: list[FileError]


class FormatOut(BaseModel):
    version: int
    example: str
    jsonSchema: dict
