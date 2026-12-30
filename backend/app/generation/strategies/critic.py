import json
from dataclasses import replace

from app.generation.llm import CallError
from app.generation.outputs import Reviews, batchSchema
from app.generation.strategies.base import Ask, GenRequest, Made, Strategy, made, prompt

CRITIC, REVISE = "critic.v1.md", "revise.v1.md"


# generator -> krytyk -> poprawka: krytyk (moze byc inny model) ocenia ze zrodlem,
# generator poprawia tylko pytania z uwagami; najwyzej req.rounds rund
class Critic(Strategy):
    name, version = "critic", "critic.v1"
    files = (CRITIC, REVISE)

    def callsPer(self, rounds: int = 1) -> int:
        return 1 + 2 * rounds

    def criticMessages(self, req: GenRequest, material: str | None, items: list[Made]) -> list[dict]:
        if material is not None:
            against, source = " against the material", f"\n<material>\n{material}\n</material>\n"
        else:
            against = " using your general knowledge"
            source = f"\nTopic: <topic>{req.topic}</topic>\n"
        listed = [{"index": i, **m.question} for i, m in enumerate(items, start=1)]
        text = prompt(CRITIC).substitute(
            against=against, source=source, questions=json.dumps(listed, ensure_ascii=False, indent=1)
        )
        return [{"role": "user", "content": text}]

    async def generate(self, ask: Ask, req: GenRequest, material: str | None, onProgress=None) -> list[Made]:
        items = await super().generate(ask, req, material, onProgress)
        for n in range(1, req.rounds + 1):
            # nieudana krytyka albo poprawka nie kasuje pytan z poprzedniej rundy (blad jest w wywolaniach)
            try:
                found, _ = await ask(
                    "critique", self.criticMessages(req, material, items), Reviews, round=n, critic=True
                )
                bad = {r.index - 1: r.problems for r in found.reviews if not r.ok}
                bad = {i: text for i, text in bad.items() if 0 <= i < len(items)}
                if not bad:
                    break
                items = await self.revise(ask, req, material, items, bad, n)
            except CallError:
                break
        return items

    # nowe wersje pytan z uwagami krytyka (reszta bez zmian)
    async def revise(self, ask: Ask, req: GenRequest, material, items: list[Made], bad: dict, n: int):
        order = sorted(bad)
        reviewed = [{**items[i].question, "review": bad[i]} for i in order]
        extra = prompt(REVISE).substitute(reviewed=json.dumps(reviewed, ensure_ascii=False, indent=1))
        # pytania, ktore zostaja, tez sa na liscie "nie powtarzaj"
        kept = [m.question["question"] for i, m in enumerate(items) if i not in bad]
        small = replace(req, count=len(order), avoid=[*req.avoid, *kept])
        data, callId = await ask(
            "revise", self.messages(small, material, extra), batchSchema(req.types), round=n
        )
        out = list(items)
        for i, new in zip(order, made(data, callId, len(order)), strict=False):
            out[i] = new
        return out
