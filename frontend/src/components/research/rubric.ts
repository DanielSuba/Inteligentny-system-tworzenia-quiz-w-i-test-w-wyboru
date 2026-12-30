import type { RatingIn } from "@/api/research";

// @@@@@@@@@ Pola slepej oceny @@@@@@@@@

export type Choice = { value: string | number | boolean; label: string }; // label: klucz tlumaczenia
export type Row = { id: string; choices: Choice[] };
export type Answers = Record<string, Choice["value"]>;

const scale: Choice[] = [1, 2, 3, 4, 5].map((n) => ({ value: n, label: String(n) }));
const bloom = ["remember", "understand", "apply", "analyze", "evaluate", "create"];

// kryteria w kolejnosci oceniania; dystraktory tylko dla pytan wyboru
export function rowsFor(hasDistractors: boolean): Row[] {
  return [
    { id: "correctness", choices: scale },
    { id: "sourceFidelity", choices: scale },
    {
      id: "unambiguous",
      choices: [
        { value: true, label: "yes" },
        { value: false, label: "no" },
      ],
    },
    ...(hasDistractors ? [{ id: "distractors", choices: scale }] : []),
    { id: "bloom", choices: bloom.map((b) => ({ value: b, label: b })) },
    { id: "language", choices: scale },
    { id: "value", choices: scale },
    {
      id: "decision",
      choices: ["accept", "edit", "reject"].map((d) => ({ value: d, label: d })),
    },
  ];
}

// pierwsze kryterium bez odpowiedzi (albo koniec listy)
export function nextRow(rows: Row[], answers: Answers): number {
  const i = rows.findIndex((r) => answers[r.id] === undefined);
  return i < 0 ? rows.length : i;
}

export function toRating(questionId: string, answers: Answers, durationMs: number): RatingIn {
  return {
    distractors: 0, // 0 = nie dotyczy
    ...answers,
    questionId,
    durationMs: Math.min(3_600_000, Math.round(durationMs)),
  } as RatingIn;
}
