import json

from app.generation.strategies.base import GenRequest, Strategy, examples


# zero-shot: sama instrukcja i zrodlo
class ZeroShot(Strategy):
    name, version = "zero_shot", "zero_shot.v2"


# few-shot: wzorcowe pytania (rozne typy) do przykladowego materialu
class FewShot(Strategy):
    name, version = "few_shot", "few_shot.v2"

    def examplesBlock(self, req: GenRequest) -> str:
        ex = examples(req.language)
        good = [q for q in ex["questions"] if q["type"] in req.types] or ex["questions"][:3]
        # pola dopasowania pokazujemy tylko wtedy, gdy sa w schemacie odpowiedzi
        return (
            "\nThe example below shows only the expected form. "
            "Never reuse its topic, facts or wording in your questions.\n"
            "\nExample material:\n"
            + ex["material"]
            + "\n\nExample of good questions for it (JSON):\n"
            + json.dumps({"questions": good}, ensure_ascii=False, indent=1)
        )
