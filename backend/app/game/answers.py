import uuid

from app.game.schemas import AnswerEvent
from app.game.state import AnswerState
from app.linktest.frozen import grade


# odpowiedz gracza na pytanie z lokalnymi kluczami, od razu oceniona (ocena nie trafia do klientow)
def readAnswer(q: dict, playerId: str, ev: AnswerEvent, ms: int) -> AnswerState:
    byKey = {o["key"]: o["sourceId"] for o in q["options"]}
    keys = [k for k in dict.fromkeys(ev.optionKeys) if k in byKey]
    ids = [uuid.UUID(byKey[k]) for k in keys]
    matches = {k: v for k, v in ev.matches.items() if k in byKey} if q["type"] == "match" else {}
    ok, fraction = grade(q, ids, ev.odp, {byKey[k]: v for k, v in matches.items()})
    return AnswerState(
        playerId=playerId,
        optionKeys=keys if q["type"] != "match" else [],
        odp=ev.odp.strip(),
        matches=matches,
        correct=ok,
        fraction=fraction,
        ms=ms,
    )
