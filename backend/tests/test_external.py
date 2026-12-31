import json

import pytest
from sqlalchemy import func, select

from app.db.session import makeSession
from app.external.parse import BadFile, readFile
from app.external.prompts import example
from app.generation.models import GeneratedQuestion, GenerationCall, GenerationJob
from app.media import linkcheck
from tests.helpers import registerAndLogin
from tests.test_quizzes import SINGLE, addQ, newQuiz
from tests.test_sources import TEXT

ALL = ["single", "multi", "true_false", "open", "match"]


def single(text="Gdzie zachodzi fotosynteza?", good=(1,), **extra):
    names = ["Mitochondria", "Chloroplasty", "Jądro", "Wakuola"]
    options = [{"text": t, "isCorrect": i in good} for i, t in enumerate(names)]
    return {"question": text, "type": "single", "options": options, **extra}


def fileOf(*questions, **extra):
    return json.dumps({"schemaVersion": 1, "questions": list(questions), **extra}, ensure_ascii=False)


def errorsOf(text):
    with pytest.raises(BadFile) as e:
        readFile(text)
    return [(x.question, x.field, x.code, x.info) for x in e.value.errors]


async def counts():
    async with makeSession() as db:
        tables = (GenerationJob, GeneratedQuestion, GenerationCall)
        return [await db.scalar(select(func.count()).select_from(t)) for t in tables]


# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
# @@@@@@@@@@@@@ Czytanie pliku @@@@@@@@@@@@
# @@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@


def test_reads_what_chats_return():
    raw = fileOf(single())
    # sam JSON, blok kodu ze zdaniem obok, tekst wokol bez bloku, BOM, sama lista
    for text in (
        raw,
        f"Oto pytania [10]:\n```json\n{raw}\n```\nPowodzenia {{:-)}}",
        f"Jasne!\n{raw}\nGotowe.",
        "\ufeff" + raw,
        json.dumps([single()]),
    ):
        assert readFile(text)[0].question == "Gdzie zachodzi fotosynteza?"
    # przyklad z promptu pasuje do formatu, null i nieznany Bloom nie przeszkadzaja
    assert [q.type for q in readFile(example(ALL, "pl", True, True))] == ALL
    q = readFile(fileOf(single(explanation=None, bloomLevel="wiedza", extra=1, difficulty="3")))[0]
    assert q.explanation == "" and q.bloomLevel == "" and q.difficulty == 3
    # znaki, ktorych baza nie przyjmie
    assert readFile('{"questions":[{"type":"open","question":"A\\u0000B\\ud800"}]}')[0].question == "AB"


def test_errors_name_question_and_field():
    assert errorsOf("Nie mogę pomóc.") == [(None, "", "json", "1")]
    # ucieta odpowiedz: numer wiersza liczony w calym tekscie
    assert errorsOf('Oto plik:\n{"questions": [\n{"question": "A",')[0][2:] == ("json", "3")
    assert errorsOf("{}") == errorsOf('{"questions": []}') == [(None, "", "noQuestions", "")]
    assert errorsOf("[1, 2]") == errorsOf('{"questions": "x"}') == [(None, "", "noQuestions", "")]
    assert errorsOf(json.dumps({"schemaVersion": 2, "questions": [single()]}))[0][2] == "version"
    bad = [
        single("x" * 501),
        {"type": "quiz", "question": " "},
        {**single(), "options": [{"text": "A"}, {"isCorrect": True}, {"text": "B", "isCorrect": "moze"}]},
        single(difficulty=7),
        "tekst",
    ]
    assert errorsOf(fileOf(*bad)) == [
        (1, "question", "tooLong", "500"),
        (2, "question", "empty", ""),
        (2, "type", "badValue", "single, multi, true_false, open, match"),
        (3, "options[2].text", "missing", ""),
        (3, "options[3].isCorrect", "badType", ""),
        (4, "difficulty", "badValue", "1, 2, 3"),
        (5, "", "badType", ""),
    ]
    assert errorsOf(fileOf(*[single()] * 101)) == [(None, "", "tooMany", "100")]


# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$
# $$$$$$$$$$$$$$$$ Prompt $$$$$$$$$$$$$$$$$
# $$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$


async def test_prompt_for_topic_and_material(client, other, outbox, monkeypatch):
    await registerAndLogin(client, outbox)
    body = {"mode": "topic", "topic": "Państwa $5", "categories": "Europa, Azja ,", "count": 20, "types": ALL}
    p = (await client.post("/api/external/prompt", json=body)).json()
    text = p["prompt"]
    assert "Write 20 questions" in text and "Państwa $5" in text and "Categories: Europa, Azja." in text
    assert '"Prawda", "Fałsz"' in text and "<material>" not in text and p["tokens"] > 100
    # przyklad w prompcie da sie wczytac
    assert len(readFile(text)) == 5
    assert (await client.post("/api/external/prompt", json={**body, "topic": " "})).status_code == 422

    files = {"file": ("a.txt", TEXT.encode(), "text/plain")}
    doc = (await client.post("/api/sources/upload", files=files)).json()
    body = {"mode": "material", "documentIds": [doc["id"]], "types": ["open"], "language": "en"}
    p = (await client.post("/api/external/prompt", json=body)).json()
    assert TEXT.strip()[:60] in p["prompt"] and "VERBATIM" in p["prompt"] and p["usedChunks"] == 0
    assert "multi:" not in p["prompt"] and '"category"' not in p["prompt"]
    # za dlugi material: wybrane fragmenty
    monkeypatch.setattr("app.external.prompts.WHOLE_TOKENS", 1)
    p = (await client.post("/api/external/prompt", json=body)).json()
    assert 1 <= p["usedChunks"] <= p["totalChunks"]

    await registerAndLogin(other, outbox, email="bartek@example.com", username="bartek")
    assert (await other.post("/api/external/prompt", json=body)).status_code == 404
    fmt = (await client.get("/api/external/format")).json()
    assert fmt["version"] == 1 and len(readFile(fmt["example"])) == 5
    assert "questions" in fmt["jsonSchema"]["properties"]


# %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
# %%%%%%%%%%%%%% Wczytanie %%%%%%%%%%%%%%%
# %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%


async def test_import_to_review_and_quiz(client, outbox):
    await registerAndLogin(client, outbox)
    quiz = await newQuiz(client)
    await addQ(client, quiz["id"], SINGLE)
    files = {"file": ("a.txt", (TEXT * 2).encode(), "text/plain")}
    doc = (await client.post("/api/sources/upload", files=files)).json()
    match = {
        "type": "match",
        "question": "Dopasuj",
        "buckets": ["A", "B"],
        "options": [{"text": "x", "bucket": "a"}, {"text": "y", "bucket": "B"}, {"text": "z", "bucket": ""}],
        "sourceQuote": "powstaje tlen",
    }
    text = fileOf(
        single(sourceQuote="Fotosynteza zachodzi w chloroplastach.", category="Rośliny"),
        single("Ile ma nóg pająk?", sourceQuote="Pająk ma osiem nóg."),
        single(SINGLE["text"], sourceQuote="powstaje tlen"),  # juz jest w quizie
        single("Dwie poprawne", good=(0, 1), sourceQuote="powstaje tlen"),
        match,
    )
    body = {
        "quizId": quiz["id"],
        "text": f"```json\n{text}\n```",
        "model": " Claude ",
        "documentIds": [doc["id"]],
    }
    res = await client.post("/api/external/import", json=body)
    assert res.status_code == 201, res.text
    job = (await client.get(f"/api/generation/jobs/{res.json()['id']}")).json()
    assert (job["status"], job["provider"], job["model"]) == ("done", "external", "Claude")
    ok, spider, dup, two, m = job["questions"]
    assert ok["grounded"] and "chloroplastach" in ok["chunkText"] and not ok["validationErrors"]
    assert spider["grounded"] is False and spider["chunkText"] is None
    assert dup["duplicateOf"] == SINGLE["text"] and two["validationErrors"] and not m["validationErrors"]

    assert (await client.post(f"/api/generated/{ok['id']}/regenerate")).json()["detail"] == "external_job"
    all_ = await client.post(f"/api/generation/jobs/{job['id']}/accept-all")
    assert all_.json() == {"accepted": 2, "skipped": 3}
    added = (await client.get(f"/api/quizzes/{quiz['id']}")).json()["questions"][1:]
    assert [(q["origin"], q["category"]) for q in added] == [("external", "Rośliny"), ("external", None)]
    async with makeSession() as db:
        call = await db.scalar(select(GenerationCall))
    assert call.rawText.startswith("```json") and call.kind == "import"

    # pochodzenie i model w eksporcie z "Testu z linku"
    for i in range(3):
        await addQ(client, quiz["id"], {**SINGLE, "text": f"Inne {i}?"})
    test = (await client.post(f"/api/quizzes/{quiz['id']}/tests", json={"title": "T"})).json()
    async with makeSession() as db:
        from app.linktest.models import QuizTest

        frozen = (await db.scalars(select(QuizTest))).one().questions
    assert test and [q["origin"] for q in frozen].count("external") == 2


async def test_bad_import_saves_nothing(client, other, outbox):
    await registerAndLogin(client, outbox)
    quiz = await newQuiz(client)
    body = {"quizId": quiz["id"], "text": fileOf(single(), {"type": "open"})}
    res = await client.post("/api/external/import", json=body)
    assert res.status_code == 422 and res.json() == {
        "detail": "import_invalid",
        "errors": [{"question": 2, "field": "question", "code": "missing", "info": ""}],
    }
    big = await client.post("/api/external/import", json={**body, "text": "x" * 1_000_001})
    assert big.status_code == 413
    assert await counts() == [0, 0, 0]
    await registerAndLogin(other, outbox, email="bartek@example.com", username="bartek")
    foreign = await other.post("/api/external/import", json={**body, "text": fileOf(single())})
    assert foreign.status_code in (403, 404) and await counts() == [0, 0, 0]


# &&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&
# &&&&&&&&&&&& Linki do mediow &&&&&&&&&&&
# &&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&&

YT = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
PAGE = "https://commons.wikimedia.org/wiki/File:Wieża_Eiffla.jpg"


# odpowiedzi serwisow bez sieci: oEmbed, obraz z Commons, strona zamiast pliku, brak pliku
async def fakeProbe(url, wantJson=False):
    if "oembed" in url:
        return (200, "", {"title": "Hymn"}) if "dQw4w9WgXcQ" in url else (400, "", {})
    if url.endswith("/dobry.png"):
        return 200, "image/png", {}
    if url.endswith("/zakaz.png"):
        return 403, "text/html", {}
    return (200, "text/html", {}) if url.endswith("/strona") else (404, "text/html", {})


async def test_media_links_are_checked(monkeypatch):
    monkeypatch.setattr(linkcheck, "probe", fakeProbe)
    cases = [
        ("video", YT, None),
        ("audio", YT, None),
        ("image", YT, "wrongType"),
        ("video", "https://youtu.be/aaaaaaaaaaa", "notFound"),
        ("video", "https://soundcloud.com/a/b", "wrongType"),
        ("image", PAGE, None),
        ("image", "https://example.com/strona", "wrongType"),
        ("image", "https://example.com/a.png", "notFound"),
        ("image", "https://example.com/zakaz.png", None),
        ("image", "https://example.com/dobry.png", None),
        ("image", "zdjęcie wieży", "invalid"),
        ("image", "http://[zly", "invalid"),
    ]
    found = await linkcheck.checkLinks([(k, u) for k, u, _ in cases])
    assert [f.error for f in found] == [e for _, _, e in cases]
    # serwis odmawia programom: obejrzy to przegladarka
    assert [i for i, f in enumerate(found) if f.unverified] == [5, 8]
    assert found[0].title == "Hymn" and found[5].title == "Wieża Eiffla.jpg"
    # strona pliku, adres bezposredni i miniatura prowadza do tego samego obrazu
    direct = "https://upload.wikimedia.org/wikipedia/commons/9/99/A_b.jpg"
    thumb = "https://upload.wikimedia.org/wikipedia/commons/thumb/9/99/A_b.jpg/800px-A_b.jpg"
    want = "https://commons.wikimedia.org/wiki/Special:FilePath/A_b.jpg?width=1280"
    page = "https://commons.wikimedia.org/wiki/File:A b.jpg"
    assert {linkcheck.directUrl("image", u) for u in (direct, thumb, page)} == {want}


# adresy z pliku pochodza z zewnatrz: serwer nie moze laczyc sie z siecia lokalna
async def test_media_link_to_local_address_is_blocked():
    for url in ("http://127.0.0.1:8000/a.png", "http://localhost/a.png", "http://169.254.169.254/a.png"):
        assert (await linkcheck.checkLink("image", url)).error == "invalid"


def test_media_fragment_formats():
    def media(**x):
        m = readFile(fileOf(single(media={"kind": "audio", "url": YT, **x})))[0].media
        return m.startS, m.endS

    assert media(startS="1:05", endS=80.5) == (65, 80)
    assert media(startS=30, endS=10) == (30, None)
    assert media(startS="refren", endS=-1) == media() == (None, None)
    assert media(kind="image", startS=5) == (None, None)
    assert errorsOf(fileOf(single(media={"kind": "gif"}))) == [
        (1, "media.kind", "badValue", "image, audio, video"),
        (1, "media.url", "missing", ""),
    ]


async def test_import_with_media(client, outbox, monkeypatch):
    monkeypatch.setattr(linkcheck, "probe", fakeProbe)
    await registerAndLogin(client, outbox)
    ask = {"mode": "topic", "topic": "Muzyka", "media": ["image", "audio"], "types": ["single", "open"]}
    text = (await client.post("/api/external/prompt", json=ask)).json()["prompt"]
    assert "Wikimedia Commons" in text and "SoundCloud" in text and ".mp4" not in text
    assert [q.media.kind for q in readFile(text)] == ["image", "audio"]
    plain = (await client.post("/api/external/prompt", json={**ask, "media": []})).json()["prompt"]
    assert "media" not in plain

    quiz = await newQuiz(client)
    file = fileOf(
        single("Jaki to utwór?", media={"kind": "audio", "url": YT, "startS": 43, "endS": 60}),
        single("Co to za budowla?", media={"kind": "image", "url": PAGE}),
        single("Kto to śpiewa?", media={"kind": "video", "url": "https://youtu.be/aaaaaaaaaaa"}),
        single("Bez mediów"),
    )
    res = await client.post("/api/external/import", json={"quizId": quiz["id"], "text": file})
    assert res.status_code == 201, res.text
    job = (await client.get(f"/api/generation/jobs/{res.json()['id']}")).json()
    song, photo, broken, none = (q["parsed"].get("media") for q in job["questions"])
    assert song["title"] == "Hymn" and song["item"]["hideVideo"] and song["item"]["startS"] == 43
    assert photo["item"]["source"] == "link" and none is None
    assert broken["error"] == "notFound" and "item" not in broken

    # hurtem nie wchodzi pytanie z niedzialajacym linkiem ani z obrazem, ktorego nikt nie sprawdzil
    path, photoId = f"/api/generation/jobs/{job['id']}/accept-all", job["questions"][1]["id"]
    bad = await client.post(path, json={"images": {photoId: False}})
    assert bad.json() == {"accepted": 2, "skipped": 2}
    assert (await client.post(path)).json() == {"accepted": 0, "skipped": 2}
    ok = await client.post(path, json={"images": {photoId: True, job["questions"][2]["id"]: True}})
    assert ok.json() == {"accepted": 1, "skipped": 1}
    added = (await client.get(f"/api/quizzes/{quiz['id']}")).json()["questions"]
    assert [q["media"] and q["media"]["source"] for q in added] == ["youtube", None, "link"]
