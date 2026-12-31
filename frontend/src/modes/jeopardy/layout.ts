import type { BoardCategory, BoardTopic } from "@/api/jeopardy";

export const MIN_CATS = 2;
export const MAX_CATS = 6;
export const MAX_TILES = 10;
const STEP = 100;

// pytania, ktorych nie ma na planszy
export function unused<Q extends { id: string }>(cats: BoardCategory[], questions: Q[]): Q[] {
  const on = new Set(cats.flatMap((c) => c.tiles.map((t) => t.questionId)));
  return questions.filter((q) => !on.has(q.id));
}

const isFull = (c: BoardCategory) => c.tiles.length >= MAX_TILES;

// przenosi pytanie do kategorii (null = poza plansze) z kolejna wartoscia
export function moveTile(
  cats: BoardCategory[],
  questionId: string,
  to: number | null,
): BoardCategory[] {
  if (to !== null && (!cats[to] || isFull(cats[to]))) return cats;
  const out = cats.map((c) => ({
    ...c,
    tiles: c.tiles.filter((t) => t.questionId !== questionId),
  }));
  if (to !== null) {
    const last = out[to].tiles.at(-1)?.value ?? 0;
    out[to].tiles.push({ questionId, value: Math.min(10000, last + STEP) });
  }
  return out;
}

// zamienia pytanie z sasiednim; wartosci zostaja na swoich polach
export function shiftTile(cats: BoardCategory[], cat: number, i: number, dir: -1 | 1) {
  const j = i + dir;
  return cats.map((c, n) => {
    if (n !== cat || !c.tiles[j]) return c;
    const tiles = c.tiles.map((t) => ({ ...t }));
    [tiles[i].questionId, tiles[j].questionId] = [tiles[j].questionId, tiles[i].questionId];
    return { ...c, tiles };
  });
}

export const setValue = (cats: BoardCategory[], cat: number, i: number, value: number) =>
  cats.map((c, n) =>
    n === cat ? { ...c, tiles: c.tiles.map((t, k) => (k === i ? { ...t, value } : t)) } : c,
  );

// temat jest wybrany, gdy choc jedno jego pytanie lezy na planszy
export function topicOn(cats: BoardCategory[], topic: BoardTopic): boolean {
  const ids = new Set(topic.questionIds);
  return cats.some((c) => c.tiles.some((t) => ids.has(t.questionId)));
}

// zaznaczenie dodaje kategorie tematu (ile sie zmiesci), odznaczenie zdejmuje je (i puste po nich kategorie)
export function toggleTopic(cats: BoardCategory[], topic: BoardTopic): BoardCategory[] {
  if (!topicOn(cats, topic))
    return cats.length >= MAX_CATS ? cats : [...cats, ...topic.categories].slice(0, MAX_CATS);
  const ids = new Set(topic.questionIds);
  return cats
    .map((c) => ({
      was: c.tiles.length,
      ...c,
      tiles: c.tiles.filter((t) => !ids.has(t.questionId)),
    }))
    .filter((c) => c.tiles.length > 0 || c.was === 0)
    .map(({ name, tiles }) => ({ name, tiles }));
}

// kod bledu planszy albo null, gdy mozna zaczynac
export function boardError(cats: BoardCategory[]): string | null {
  if (cats.length < MIN_CATS) return "fewCategories";
  if (cats.some((c) => !c.name.trim())) return "noName";
  if (cats.some((c) => !c.tiles.length)) return "emptyCategory";
  if (cats.some((c) => c.tiles.some((t) => !(t.value >= 10 && t.value <= 10000))))
    return "badValue";
  return null;
}
