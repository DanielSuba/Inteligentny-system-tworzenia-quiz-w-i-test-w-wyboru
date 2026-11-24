import math
from collections import defaultdict

# wskaznik dyskryminacji dopiero od tylu pelnych podejsc (przy mniejszej liczbie grupy 27% to 2-3 osoby)
MIN_FOR_D = 30
GROUP = 0.27


# grupy najlepszych i najslabszych 27% wedlug wyniku calkowitego (co najmniej 1 osoba)
def groups(attempts: list[dict]) -> tuple[set, set]:
    ranked = sorted(attempts, key=lambda a: (a["score"], a["id"]))
    k = max(1, math.floor(GROUP * len(ranked) + 0.5))
    return {a["id"] for a in ranked[-k:]}, {a["id"] for a in ranked[:k]}


# analiza pytan z pelnych podejsc: trudnosc p, dyskryminacja D, wybor opcji, sredni czas.
# attempts: [{"id", "score"}], answers: [{"attemptId", "questionId", "answer", "isCorrect", "responseMs"}]
def itemStats(questions: list[dict], attempts: list[dict], answers: list[dict]) -> list[dict]:
    done = {a["id"] for a in attempts}
    top, bottom = groups(attempts) if len(attempts) >= MIN_FOR_D else (set(), set())
    byQuestion = defaultdict(list)
    for ans in answers:
        if ans["attemptId"] in done:
            byQuestion[ans["questionId"]].append(ans)

    out = []
    for pos, q in enumerate(questions):
        rows = byQuestion.get(q["id"], [])
        chosen = defaultdict(int)
        for r in rows:
            for oid in r["answer"].get("optionIds", []):
                chosen[str(oid)] += 1
        p = sum(r["isCorrect"] for r in rows) / len(rows) if rows else None
        d = None
        if top:
            pTop = share([r for r in rows if r["attemptId"] in top])
            pBottom = share([r for r in rows if r["attemptId"] in bottom])
            d = round(pTop - pBottom, 4) if pTop is not None and pBottom is not None else None
        out.append(
            {
                "questionId": q["id"],
                "position": pos,
                "type": q["type"],
                "text": q["text"],
                "answered": len(rows),
                "p": round(p, 4) if p is not None else None,
                "d": d,
                "meanMs": round(sum(r["responseMs"] for r in rows) / len(rows)) if rows else None,
                "options": [
                    {"id": o["id"], "text": o["text"], "isCorrect": o["isCorrect"], "chosen": chosen[o["id"]]}
                    for o in q["options"]
                ],
            }
        )
    return out


def share(rows: list[dict]) -> float | None:
    return sum(r["isCorrect"] for r in rows) / len(rows) if rows else None
