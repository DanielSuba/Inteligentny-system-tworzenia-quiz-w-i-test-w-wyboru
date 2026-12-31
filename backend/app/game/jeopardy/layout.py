from app.game.jeopardy.schemas import (
    MAX_CATS,
    MAX_TILES,
    MIN_CATS,
    Board,
    BoardDraft,
    BoardQuestion,
    BoardTile,
    BoardTopic,
    DraftCategory,
)
from app.quizzes.models import Question, Quiz

STEP = 100  # wartosci pol: 100, 200, 300...
NAMES = {"pl": "Kategoria", "en": "Category"}


# pola kategorii od najlatwiejszego; wlasne punkty pytan tylko, gdy sa kompletne i rozne
def tiles(questions: list[Question]) -> list[BoardTile]:
    points = [q.points for q in questions]
    own = all(p and p >= 10 for p in points) and len(set(points)) == len(points)
    ordered = sorted(questions, key=lambda q: (q.points if own else q.difficulty, q.position))
    return [
        BoardTile(questionId=str(q.id), value=q.points if own else STEP * (i + 1))
        for i, q in enumerate(ordered)
    ]


# dzieli pytania na pelne kategorie po 10, reszta w ostatniej (21 -> 10, 10, 1);
# rozdaje po kolei od najlatwiejszych, zeby kazda kategoria miala rozna trudnosc
def split(questions: list[Question], limit: int = MAX_CATS, atLeast: int = 1) -> list[list[Question]]:
    ordered = sorted(questions, key=lambda q: (q.difficulty, q.position))
    room = limit * MAX_TILES
    if len(ordered) > room:
        ordered = [ordered[i * (len(ordered) - 1) // (room - 1)] for i in range(room)]
    size, n = MAX_TILES, -(-len(ordered) // MAX_TILES)
    if n < atLeast:
        n = min(atLeast, len(ordered))
        size = -(-len(ordered) // n)
    sizes = [size] * (n - 1) + [len(ordered) - size * (n - 1)]
    out: list[list[Question]] = [[] for _ in sizes]
    i = 0
    for q in ordered:
        while len(out[i % n]) >= sizes[i % n]:
            i += 1
        out[i % n].append(q)
        i += 1
    return out


# kategorie z jednej nazwy: "Chemia" albo "Chemia 1", "Chemia 2"...
def named(name: str, questions: list[Question]) -> list[DraftCategory]:
    parts = split(questions)
    if len(parts) == 1:
        return [DraftCategory(name=name[:50], tiles=tiles(questions))]
    return [DraftCategory(name=f"{name[:47]} {i + 1}", tiles=tiles(p)) for i, p in enumerate(parts)]


# pytania wedlug kategorii (bez rozrozniania wielkosci liter) i te bez kategorii
def grouped(quiz: Quiz) -> tuple[list[tuple[str, list[Question]]], list[Question]]:
    byName: dict[str, tuple[str, list[Question]]] = {}
    loose: list[Question] = []
    for q in quiz.questions:
        name = (q.category or "").strip()
        if name:
            byName.setdefault(name.lower(), (name, []))[1].append(q)
        else:
            loose.append(q)
    return sorted(byName.values(), key=lambda g: -len(g[1])), loose


# tematy quizu: jego kategorie, a pytania bez kategorii jako jeden temat z tytulem quizu
def topics(quiz: Quiz) -> list[BoardTopic]:
    groups, loose = grouped(quiz)
    groups += [(quiz.title, loose)] if loose else []
    return [
        BoardTopic(
            id=f"{quiz.id}:{i}",
            quizId=str(quiz.id),
            quizTitle=quiz.title,
            name=name[:50],
            questionIds=[str(q.id) for q in qs],
            categories=named(name, qs),
        )
        for i, (name, qs) in enumerate(groups)
    ]


# plansza z kategorii pytan; bez kategorii (albo z jedna) dochodza pytania bez kategorii
def propose(quiz: Quiz) -> list[DraftCategory]:
    groups, loose = grouped(quiz)
    # najpierw po jednej kategorii z kazdej nazwy, potem ich dalsze czesci, dopoki jest miejsce
    parts = [(k, g, c) for g, (name, qs) in enumerate(groups) for k, c in enumerate(named(name, qs))]
    parts = sorted(parts, key=lambda p: p[:2])[:MAX_CATS]
    out = [c for _, _, c in sorted(parts, key=lambda p: (p[1], p[0]))]
    if len(out) < MIN_CATS and loose:
        word = NAMES.get(quiz.language, NAMES["en"])
        rest = split(loose, MAX_CATS - len(out), MIN_CATS - len(out))
        first = len(out) + 1
        out += [DraftCategory(name=f"{word} {first + i}", tiles=tiles(p)) for i, p in enumerate(rest)]
    return out


def questionIds(quizzes: list[Quiz]) -> set[str]:
    return {str(q.id) for quiz in quizzes for q in quiz.questions}


# id pytan z zapisanego ukladu (moga byc tez z innych quizow)
def savedIds(quiz: Quiz) -> list[str]:
    return [t["questionId"] for c in (quiz.jeopardyBoard or {}).get("categories", []) for t in c["tiles"]]


# zapisany uklad bez pytan, ktorych juz nie ma albo sa niedostepne; extra = inne quizy na planszy
def savedBoard(quiz: Quiz, extra: list[Quiz]) -> list[DraftCategory]:
    ids = questionIds([quiz, *extra])
    out = []
    for c in (quiz.jeopardyBoard or {}).get("categories", []):
        left = [BoardTile(**t) for t in c["tiles"] if t["questionId"] in ids]
        if left:
            out.append(DraftCategory(name=c["name"], tiles=left))
    return out


def draft(quiz: Quiz, isOwner: bool, fresh: bool = False, extra: list[Quiz] | None = None) -> BoardDraft:
    quizzes = [quiz, *(extra or [])]
    saved = [] if fresh else savedBoard(quiz, quizzes[1:])
    return BoardDraft(
        categories=saved or propose(quiz),
        topics=[t for x in quizzes for t in topics(x)],
        questions=[
            BoardQuestion(id=str(q.id), quizId=str(x.id), type=q.type, text=q.text, difficulty=q.difficulty)
            for x in quizzes
            for q in x.questions
        ],
        saved=bool(saved),
        canSave=isOwner,
    )


# plansza z formularza zawiera tylko pytania z tych quizow
def fits(quizzes: list[Quiz], board: Board) -> bool:
    ids = questionIds(quizzes)
    return all(t.questionId in ids for c in board.categories for t in c.tiles)


# uklad do zapisania w quizie; nietknieta propozycja nie jest zapisywana, zeby nadazala za pytaniami
def toSave(quiz: Quiz, board: Board) -> dict | None:
    data = board.model_dump()
    same = data["categories"] == [c.model_dump() for c in propose(quiz)]
    return None if same else data
