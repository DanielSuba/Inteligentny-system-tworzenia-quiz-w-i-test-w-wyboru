from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.generation.outputs import Bloom

RUBRIC_VERSION = "judge.v1"
Score = Annotated[int, Field(ge=1, le=5)]
SCALES = ("correctness", "sourceFidelity", "distractors", "language", "value")  # skale 1-5
CRITERIA = (*SCALES, "unambiguous", "bloom")


# rubryka z planu badan: ta sama dla czlowieka i sedziego AI
class Rubric(BaseModel):
    correctness: Score
    sourceFidelity: Score
    unambiguous: bool
    distractors: int = Field(ge=0, le=5)  # 0 = nie dotyczy (brak blednych opcji)
    bloom: Bloom
    language: Score
    value: Score


# odpowiedz sedziego: najpierw uzasadnienie, potem oceny
class JudgeOut(BaseModel):
    rationale: str
    correctness: Score
    sourceFidelity: Score
    unambiguous: bool
    distractors: int = Field(ge=0, le=5)
    bloom: Bloom
    language: Score
    value: Score


def hasDistractors(kind: str) -> bool:
    return kind in ("single", "multi")


# oceny do zapisu: dystraktory tylko dla pytan wyboru (inaczej brak oceny, a nie zero)
def cleanScores(data: Rubric | JudgeOut, kind: str) -> dict:
    out = {c: getattr(data, c) for c in CRITERIA}
    if not hasDistractors(kind) or out["distractors"] == 0:
        out["distractors"] = None
    return out


# %%%%%%%%%%% Pytania kontrolne %%%%%%%%%%%

ErrorType = Literal["wrong_answer", "two_correct", "off_source", "bad_distractor"]


# czy sedzia zauwazyl blad danego typu (ocena wlasciwego kryterium co najwyzej 2)
def detected(errorType: str, s: dict) -> bool:
    low = lambda name: s.get(name) is not None and s[name] <= 2  # noqa: E731
    return {
        # zla odpowiedz albo dwie poprawne: licza sie oba kryteria, bo opisuja ten sam blad
        "wrong_answer": low("correctness"),
        "two_correct": not s.get("unambiguous", True) or low("correctness"),
        "off_source": low("sourceFidelity"),
        "bad_distractor": low("distractors"),
    }[errorType]
