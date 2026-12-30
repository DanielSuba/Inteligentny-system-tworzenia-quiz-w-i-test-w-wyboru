import hashlib
import json
from abc import ABC
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from string import Template
from typing import Any
from uuid import UUID

from app.generation.outputs import batchSchema

PROMPTS = Path(__file__).resolve().parents[2] / "ai" / "prompts"
DIFFICULTY = {0: "mixed (easy, medium and hard)", 1: "easy", 2: "medium", 3: "hard"}
LANG = {"pl": ("Polish", "Prawda", "Fałsz"), "en": ("English", "True", "False")}
MATCH_RULE = (
    "- match: sort items into groups. buckets: 2-4 group names; options: 4-8 short items, each with\n"
    '  bucket = the exact name of its group, or "" for at most 2 items that fit no group.\n'
)
SYSTEM, MATERIAL, TOPIC = "system.v2.md", "material.v2.md", "topic.v2.md"
MAX_AVOID = 30  # tyle wczesniejszych pytan najwyzej trafia do promptu

# ask(krok, wiadomosci, schemat, ...) -> (odpowiedz, id wywolania); daje je runner (app/generation/calls.py)
Ask = Callable[..., Awaitable[tuple[Any, UUID]]]


@dataclass
class GenRequest:
    count: int
    types: list[str]
    difficulty: int
    language: str
    focus: str = ""
    topic: str = ""
    avoid: list[str] = field(default_factory=list)  # pytania, ktorych model ma nie powtarzac
    rounds: int = 1  # generator-krytyk: najwyzej tyle rund poprawek


# pytanie od modelu i wywolanie, z ktorego pochodzi
@dataclass
class Made:
    question: dict
    callId: UUID


@lru_cache
def prompt(name: str) -> Template:
    return Template((PROMPTS / name).read_text(encoding="utf-8"))


@lru_cache
def examples(language: str) -> dict:
    return json.loads((PROMPTS / "examples" / f"{language}.json").read_text(encoding="utf-8"))


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@ Strategia @@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


# wspolny interfejs: nowa strategia = nowa klasa (wlasne prompty i kroki w generate)
class Strategy(ABC):
    name: str
    version: str
    files: tuple[str, ...] = ()  # dodatkowe szablony strategii (do skrotu promptu)

    # ile wywolan modelu zuzywa jedna porcja pytan (limit dzienny, szacunek)
    def callsPer(self, rounds: int = 1) -> int:
        return 1

    def examplesBlock(self, req: GenRequest) -> str:
        return ""

    def system(self, req: GenRequest, withMaterial: bool) -> str:
        lang, yes, no = LANG[req.language]
        rule = (
            "sourceQuote: copy a short, VERBATIM fragment of the material that supports the answer."
            if withMaterial
            else "sourceQuote: leave empty (there is no material)."
        )
        return prompt(SYSTEM).substitute(
            language=lang,
            types=", ".join(req.types),
            difficulty=DIFFICULTY[req.difficulty],
            trueWord=yes,
            falseWord=no,
            matchRule=MATCH_RULE if "match" in req.types else "",
            sourceRule=rule,
            examples=self.examplesBlock(req),
        )

    # wiadomosci dla modelu: z fragmentem materialu albo z samym tematem
    def messages(self, req: GenRequest, material: str | None, extra: str = "") -> list[dict]:
        common = {"count": req.count, "avoid": avoidBlock(req.avoid), "extra": extra}
        if material is not None:
            focus = f"Focus on: {req.focus}" if req.focus.strip() else ""
            user = prompt(MATERIAL).substitute(focus=focus, material=material, **common)
        else:
            user = prompt(TOPIC).substitute(topic=req.topic, **common)
        return [
            {"role": "system", "content": self.system(req, material is not None)},
            {"role": "user", "content": user},
        ]

    # jedna porcja pytan; proste strategie = jedno wywolanie
    async def generate(self, ask: Ask, req: GenRequest, material: str | None, onProgress=None) -> list[Made]:
        messages = self.messages(req, material)
        data, callId = await ask("questions", messages, batchSchema(req.types), onProgress=onProgress)
        return made(data, callId, req.count)

    def versionOf(self, mode: str) -> str:
        source = MATERIAL if mode == "material" else TOPIC
        return f"{self.version}+{SYSTEM.removesuffix('.md')}+{source.removesuffix('.md')}"

    # skrot szablonow, przykladow i schematu (bez materialu): grupuje zadania z tym samym promptem
    def templateHash(self, mode: str, language: str, types: list[str]) -> str:
        files = [SYSTEM, MATERIAL if mode == "material" else TOPIC, *self.files]
        # do przykladow trafia tylko tresc z pustego zapytania, wiec zmiana przykladow zmienia skrot
        block = self.examplesBlock(GenRequest(1, types, 0, language))
        parts = [self.version, *(prompt(f).template for f in files), MATCH_RULE, block]
        parts.append(json.dumps(batchSchema(types).model_json_schema(), sort_keys=True))
        return hashlib.sha256("\0".join(parts).encode()).hexdigest()


def made(data, callId: UUID, count: int) -> list[Made]:
    return [Made(q.model_dump(), callId) for q in data.questions[:count]]


# lista juz istniejacych pytan z tego samego zrodla (zeby model ich nie powtarzal)
def avoidBlock(avoid: list[str]) -> str:
    if not avoid:
        return ""
    lines = "\n".join(f"- {' '.join(q.split())}" for q in avoid[-MAX_AVOID:])
    head = "These questions already exist. Do not repeat or rephrase them, ask about something else:"
    return f"\n{head}\n{lines}\n"
