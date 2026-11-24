import csv
import io

from app.config import getSettings
from app.linktest.analysis import MIN_FOR_D, itemStats
from tests.helpers import registerAndLogin
from tests.test_linktest import guestClient
from tests.test_quizzes import addQ, newQuiz

# 5 pytan jednokrotnego wyboru: opcja 0 poprawna, 1-2 bledne
QUESTIONS = [
    {
        "type": "single",
        "text": f"Pytanie {i}?",
        "options": [{"text": "Dobra", "isCorrect": True}, {"text": "Zla A"}, {"text": "Zla B"}],
    }
    for i in range(5)
]


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@ Reczne wyliczenie @@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


def test_item_stats_small_example():
    q = [
        {
            "id": "q1",
            "type": "single",
            "text": "?",
            "options": [
                {"id": "a", "text": "A", "isCorrect": True},
                {"id": "b", "text": "B", "isCorrect": False},
            ],
        }
    ]
    attempts = [{"id": i, "score": i} for i in range(4)]
    answers = [
        {
            "attemptId": 0,
            "questionId": "q1",
            "answer": {"optionIds": ["b"]},
            "isCorrect": False,
            "responseMs": 1000,
        },
        {
            "attemptId": 1,
            "questionId": "q1",
            "answer": {"optionIds": ["a"]},
            "isCorrect": True,
            "responseMs": 2000,
        },
        {
            "attemptId": 2,
            "questionId": "q1",
            "answer": {"optionIds": ["a"]},
            "isCorrect": True,
            "responseMs": 3000,
        },
        {
            "attemptId": 3,
            "questionId": "q1",
            "answer": {"optionIds": ["a"]},
            "isCorrect": True,
            "responseMs": 4000,
        },
        {
            "attemptId": 99,
            "questionId": "q1",
            "answer": {"optionIds": ["b"]},
            "isCorrect": False,
            "responseMs": 1,
        },
    ]
    s = itemStats(q, attempts, answers)[0]
    # podejscie 99 nie jest pelne: nie liczy sie
    assert s["answered"] == 4 and s["p"] == 0.75 and s["meanMs"] == 2500
    assert [o["chosen"] for o in s["options"]] == [3, 1]
    assert s["d"] is None  # za malo podejsc na D


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@ Symulacja 30 podejsc @@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


# uczestnik i odpowiada dobrze na pytanie k, gdy k < umiejetnosc(i); zle wybiera "Zla A" albo "Zla B"
def ability(i: int) -> int:
    return i % 6  # 0..5 dobrych odpowiedzi


async def test_simulation_30_attempts_matches_manual(client, outbox, monkeypatch):
    # kazdy uczestnik z innego adresu (limit nowych podejsc liczy sie na adres)
    monkeypatch.setattr(getSettings(), "trustProxy", True)
    await registerAndLogin(client, outbox)
    quiz = await newQuiz(client, "Symulacja")
    for body in QUESTIONS:
        assert (await addQ(client, quiz["id"], body)).status_code == 201
    test = (await client.post(f"/api/quizzes/{quiz['id']}/tests", json={})).json()
    full = (await client.get(f"/api/quizzes/{quiz['id']}")).json()["questions"]
    index = {q["id"]: k for k, q in enumerate(full)}
    opts = {q["id"]: [o["id"] for o in q["options"]] for q in full}

    picks = {}  # (uczestnik, pytanie) -> id opcji
    guest = await guestClient()
    for i in range(MIN_FOR_D):
        guest.headers.pop("X-Attempt-Token", None)
        guest.headers["X-Forwarded-For"] = f"10.1.0.{i}"
        state = (
            await guest.post(
                f"/api/test/{test['token']}/attempts", json={"nickname": f"u{i}", "consent": True}
            )
        ).json()
        guest.headers["X-Attempt-Token"] = state.pop("attemptToken")
        while state["question"]:
            qid = state["question"]["id"]
            k = index[qid]
            pick = opts[qid][0] if k < ability(i) else opts[qid][1 + (i + k) % 2]
            picks[(i, k)] = pick
            state = (
                await guest.post(
                    f"/api/test/{test['token']}/attempt/answer", json={"questionId": qid, "optionIds": [pick]}
                )
            ).json()
        assert state["result"]["score"] == ability(i)
    await guest.aclose()

    # reczne wyliczenie: p, rozklad opcji, D z grup 27% (8 osob z 30) wedlug wyniku
    n = MIN_FOR_D
    k27 = round(0.27 * n)
    analysis = (await client.get(f"/api/tests/{test['id']}/analysis")).json()
    assert analysis["started"] == n and analysis["finished"] == n
    for item in analysis["items"]:
        k = item["position"]
        good = [i for i in range(n) if picks[(i, k)] == opts[full[k]["id"]][0]]
        assert item["p"] == round(len(good) / n, 4)
        expected = [sum(1 for i in range(n) if picks[(i, k)] == oid) for oid in opts[full[k]["id"]]]
        assert [o["chosen"] for o in item["options"]] == expected
        # grupy 27% wedlug wyniku; przy remisach wybor osob nie zmienia D,
        # bo poprawnosc zalezy tylko od wyniku (umiejetnosci) uczestnika
        top = sorted(range(n), key=lambda i: ability(i))[-k27:]
        bottom = sorted(range(n), key=lambda i: ability(i))[:k27]
        pTop = sum(1 for i in top if k < ability(i)) / k27
        pBottom = sum(1 for i in bottom if k < ability(i)) / k27
        assert item["d"] == round(pTop - pBottom, 4)


async def test_csv_export_has_one_row_per_answer(client, outbox):
    await registerAndLogin(client, outbox)
    quiz = await newQuiz(client, "Eksport")
    for body in QUESTIONS:
        await addQ(client, quiz["id"], body)
    test = (await client.post(f"/api/quizzes/{quiz['id']}/tests", json={})).json()
    guest = await guestClient()
    state = (
        await guest.post(f"/api/test/{test['token']}/attempts", json={"nickname": "Ola", "consent": True})
    ).json()
    guest.headers["X-Attempt-Token"] = state.pop("attemptToken")
    while state["question"]:
        q = state["question"]
        state = (
            await guest.post(
                f"/api/test/{test['token']}/attempt/answer",
                json={"questionId": q["id"], "optionIds": [q["options"][0]["id"]]},
            )
        ).json()
    await guest.aclose()
    res = await client.get(f"/api/tests/{test['id']}/export.csv")
    assert res.status_code == 200 and res.headers["content-type"].startswith("text/csv")
    rows = list(csv.DictReader(io.StringIO(res.text.lstrip("﻿"))))
    assert len(rows) == 5 and rows[0]["finished"] == "1" and rows[0]["origin"] == "manual"
    assert {"model", "strategy", "generation_job_id", "response_ms", "is_correct"} <= set(rows[0])
