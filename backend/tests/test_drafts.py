from datetime import UTC, datetime, timedelta

from sqlalchemy import update

from app.db.session import makeSession
from app.quizzes.models import Quiz
from tests.helpers import registerAndLogin
from tests.test_quizzes import SINGLE, addQ, newQuiz


async def makeOld(quizId: str) -> None:
    async with makeSession() as db:
        await db.execute(
            update(Quiz).where(Quiz.id == quizId).values(createdAt=datetime.now(UTC) - timedelta(hours=25))
        )
        await db.commit()


# nowy quiz jest szkicem; pytanie albo "Zachowaj" konczy szkic; pusty stary szkic znika
async def test_draft_keep_and_cleanup(client, outbox):
    await registerAndLogin(client, outbox)
    empty = await newQuiz(client, "Pusty")
    kept = await newQuiz(client, "Zachowany")
    filled = await newQuiz(client, "Z pytaniem")
    fresh = await newQuiz(client, "Swiezy")
    assert empty["isDraft"] and fresh["isDraft"]

    res = await client.post(f"/api/quizzes/{kept['id']}/keep")
    assert res.status_code == 200 and not res.json()["isDraft"]
    await addQ(client, filled["id"], SINGLE)
    assert not (await client.get(f"/api/quizzes/{filled['id']}")).json()["isDraft"]

    for q in (empty, kept, filled):
        await makeOld(q["id"])
    titles = sorted(q["title"] for q in (await client.get("/api/quizzes")).json())
    # stary pusty szkic usuniety, swiezy szkic jeszcze zostaje
    assert titles == ["Swiezy", "Z pytaniem", "Zachowany"]
    assert (await client.get(f"/api/quizzes/{empty['id']}")).status_code == 404
