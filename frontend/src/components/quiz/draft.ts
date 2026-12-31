import type { Media } from "@/api/media";
import type { GenParsed } from "@/api/generation";
import type { Option, QType, Question, QuestionIn, Scoring } from "@/api/quizzes";

// pytanie w trakcie edycji (liczby jako tekst, bo to pola formularza)
export type Draft = {
  id?: string;
  type: QType;
  text: string;
  explanation: string;
  difficulty: number;
  timeLimitS: string;
  points: string;
  category: string;
  media: Media | null;
  options: Option[];
  accepted: string[];
  fuzzyThreshold: number;
  caseSensitive: boolean;
  ignoreAccents: boolean;
  // dopasowanie
  buckets: string[];
  matchScoring: Scoring;
  maxErrors: number;
  penalty: number;
};

const matchDefaults = {
  buckets: [] as string[],
  matchScoring: "all" as Scoring,
  maxErrors: 0,
  penalty: 25,
};

type Labels = { yes: string; no: string };

export function toDraft(q: Question): Draft {
  return {
    id: q.id,
    type: q.type,
    text: q.text,
    explanation: q.explanation,
    difficulty: q.difficulty,
    timeLimitS: q.timeLimitS?.toString() ?? "",
    points: q.points?.toString() ?? "",
    category: q.category ?? "",
    media: q.media,
    options: q.options.map((o) => ({ text: o.text, isCorrect: o.isCorrect, bucket: o.bucket })),
    accepted: q.accepted.length ? q.accepted : [""],
    fuzzyThreshold: q.fuzzyThreshold,
    caseSensitive: q.caseSensitive,
    ignoreAccents: q.ignoreAccents,
    buckets: q.buckets,
    matchScoring: q.matchScoring,
    maxErrors: q.maxErrors,
    penalty: q.penalty,
  };
}

const blankOptions = (n: number): Option[] =>
  Array.from({ length: n }, () => ({ text: "", isCorrect: false }));

export function emptyDraft(type: QType, labels: Labels): Draft {
  return changeType(
    {
      type: "single",
      text: "",
      explanation: "",
      difficulty: 2,
      timeLimitS: "",
      points: "",
      category: "",
      media: null,
      options: blankOptions(4),
      accepted: [""],
      fuzzyThreshold: 85,
      caseSensitive: false,
      ignoreAccents: true,
      ...matchDefaults,
    },
    type,
    labels,
  );
}

// zmiana typu pytania z zachowaniem tego, co sie da
export function changeType(d: Draft, type: QType, labels: Labels): Draft {
  if (type === "true_false") {
    return {
      ...d,
      type,
      options: [
        { text: labels.yes, isCorrect: true },
        { text: labels.no, isCorrect: false },
      ],
    };
  }
  if (type === "open") return { ...d, type, accepted: d.accepted.length ? d.accepted : [""] };
  if (type === "match") {
    // teksty opcji zostaja jako elementy, na zmiane w dwoch wiadrach
    const items = d.type === "true_false" || d.type === "open" ? blankOptions(4) : d.options;
    return {
      ...d,
      type,
      buckets: d.buckets.length >= 2 ? d.buckets : ["", ""],
      options: items.map((o, i) => ({ text: o.text, isCorrect: false, bucket: i % 2 })),
    };
  }

  let options =
    d.type === "true_false" || d.type === "open"
      ? blankOptions(4)
      : d.options.slice(0, 10).map((o) => ({ text: o.text, isCorrect: o.isCorrect }));
  if (type === "single") {
    // przy jednokrotnym wyborze zostaje najwyzej jedna poprawna
    const first = options.findIndex((o) => o.isCorrect);
    options = options.map((o, i) => ({ ...o, isCorrect: i === first }));
  }
  return { ...d, type, options };
}

// sprawdza pytanie przed zapisem; zwraca klucz bledu albo null
export function validate(d: Draft): string | null {
  if (!d.text.trim()) return "errors.textRequired";
  if (d.type === "open") {
    return d.accepted.some((a) => a.trim()) ? null : "errors.acceptedMin";
  }
  if (d.options.length < 2) return "errors.optionsMin";
  if (d.options.some((o) => !o.text.trim())) return "errors.optionEmpty";
  const texts = d.options.map((o) => o.text.trim().toLowerCase());
  if (new Set(texts).size !== texts.length) return "errors.optionsDuplicate";
  if (d.type === "match") return validateMatch(d);
  const good = d.options.filter((o) => o.isCorrect).length;
  if (d.type !== "multi" && good !== 1) return "errors.oneCorrect";
  if (d.type === "multi" && good < 1) return "errors.someCorrect";
  return null;
}

// dopasowanie: wiadra nazwane i rozne, choc jeden element w wiadrze, mniej bledow niz elementow
function validateMatch(d: Draft): string | null {
  const names = d.buckets.map((b) => b.trim().toLowerCase());
  if (names.some((b) => !b)) return "errors.bucketEmpty";
  if (new Set(names).size !== names.length) return "errors.bucketsDuplicate";
  if (d.options.every((o) => o.bucket == null)) return "errors.matchNoBucket";
  if (d.maxErrors >= d.options.length) return "errors.maxErrors";
  return null;
}

const num = (s: string) => (s.trim() ? Number(s) : null);

export function toPayload(d: Draft): QuestionIn {
  const isOpen = d.type === "open";
  const isMatch = d.type === "match";
  return {
    type: d.type,
    text: d.text.trim(),
    explanation: d.explanation.trim(),
    difficulty: d.difficulty,
    timeLimitS: num(d.timeLimitS),
    points: num(d.points),
    category: d.category.trim() || null,
    mediaId: d.media?.id ?? null,
    options: isOpen
      ? []
      : d.options.map((o) => ({
          text: o.text.trim(),
          isCorrect: isMatch ? false : o.isCorrect,
          bucket: isMatch ? (o.bucket ?? null) : null,
        })),
    accepted: isOpen ? d.accepted.map((a) => a.trim()).filter(Boolean) : [],
    fuzzyThreshold: d.fuzzyThreshold,
    caseSensitive: d.caseSensitive,
    ignoreAccents: d.ignoreAccents,
    buckets: isMatch ? d.buckets.map((b) => b.trim()) : [],
    matchScoring: d.matchScoring,
    maxErrors: isMatch ? d.maxErrors : 0,
    penalty: d.penalty,
  };
}

// dopasowanie od modelu: nazwy grup zamienione na numery wiader (nieznana albo pusta = pulapka)
function matchFrom(p: GenParsed) {
  const buckets = p.buckets ?? [];
  const names = buckets.map((b) => b.trim().toLowerCase());
  const options = (p.options ?? []).map((o) => {
    const i = names.indexOf((o.bucket ?? "").trim().toLowerCase());
    return { text: o.text, isCorrect: false, bucket: i < 0 ? null : i };
  });
  return { ...matchDefaults, buckets, options };
}

// pytanie od modelu AI -> szkic do poprawienia w edytorze
export function fromGenerated(p: GenParsed): Draft {
  return {
    type: p.type,
    text: p.question ?? "",
    explanation: p.explanation ?? "",
    difficulty: p.difficulty ?? 2,
    timeLimitS: "",
    points: "",
    category: p.category ?? "",
    media: p.media?.item ?? null,
    options:
      p.type === "open"
        ? []
        : (p.options ?? []).map((o) => ({ text: o.text, isCorrect: !!o.isCorrect })),
    accepted: p.type === "open" && p.acceptedAnswers?.length ? p.acceptedAnswers : [""],
    fuzzyThreshold: 85,
    caseSensitive: false,
    ignoreAccents: true,
    ...(p.type === "match" ? matchFrom(p) : matchDefaults),
  };
}
