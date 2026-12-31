import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.generation.outputs import QType

# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$
# $$$$$$$$$$$$$$$$$ API $$$$$$$$$$$$$$$$$$$
# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$


Provider = Literal["openrouter", "openai", "anthropic", "google", "lmstudio"]
StrategyName = Literal["few_shot", "zero_shot", "two_step", "critic"]


class ModelRef(BaseModel):
    provider: Provider
    model: str = Field(min_length=1, max_length=120)


class JobIn(BaseModel):
    quizId: uuid.UUID
    provider: Provider
    model: str = Field(min_length=1, max_length=120)
    strategy: StrategyName = "few_shot"
    critic: ModelRef | None = None  # strategia "critic": model krytyka (brak = ten sam model)
    rounds: int = Field(default=1, ge=1, le=2)  # strategia "critic": najwyzej tyle rund poprawek
    mode: Literal["material", "topic"]
    documentIds: list[uuid.UUID] = Field(default_factory=list, max_length=20)
    topic: str = Field(default="", max_length=300)  # tryb "z tematu"
    focus: str = Field(default="", max_length=300)  # tematy przewodnie w trybie "z materialu"
    count: int = Field(default=10, ge=1, le=50)
    types: list[QType] = Field(default_factory=lambda: ["single"], min_length=1)
    difficulty: int = Field(default=0, ge=0, le=3)  # 0 = mieszana
    language: Literal["pl", "en"] = "pl"
    temperature: float = Field(default=0.7, ge=0, le=1.5)

    @model_validator(mode="after")
    def checkSource(self):
        if self.mode == "material" and not self.documentIds:
            raise ValueError("tryb z materialu wymaga co najmniej jednego materialu")
        if self.mode == "topic" and not self.topic.strip():
            raise ValueError("tryb z tematu wymaga tematu")
        return self


class EstimateOut(BaseModel):
    tokensIn: int
    tokensOut: int
    costUsd: float | None


# obrazy z linkow obejrzane w przegladarce: id pytania -> czy obraz sie wczytal
class AcceptAllIn(BaseModel):
    images: dict[uuid.UUID, bool] = Field(default_factory=dict, max_length=500)


class GenQuestionOut(BaseModel):
    id: uuid.UUID
    idx: int
    parsed: dict
    chunkText: str | None
    grounded: bool | None
    groundingScore: float | None
    duplicateOf: str | None
    validationErrors: list[str]
    status: Literal["pending", "accepted", "edited", "rejected", "replaced"]


class JobOut(BaseModel):
    id: uuid.UUID
    quizId: uuid.UUID | None  # brak: zadanie z eksperymentu
    sourceMode: str
    strategy: str
    provider: str
    model: str
    keySource: str
    promptVersion: str
    params: dict
    status: Literal["queued", "running", "done", "error"]
    progress: int
    calls: int
    tokensIn: int
    tokensOut: int
    tokensEstimated: bool = False
    costUsd: float | None
    durationMs: int
    retries: int
    error: str | None
    createdAt: datetime
    questions: list[GenQuestionOut] = []
