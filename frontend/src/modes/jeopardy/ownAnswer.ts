import type { JeopardyView } from "@/api/jeopardy";

type Q = NonNullable<JeopardyView["question"]>;
type A = NonNullable<JeopardyView["me"]>["answer"];

// wlasna odpowiedz slowami
export function ownAnswer(q: Q, a: A): string {
  if (!a) return "";
  const { optionKeys = [], odp = "", matches = {} } = a;
  if (q.type === "open") return odp;
  if (q.type === "match")
    return q.options
      .filter((o) => matches[o.key] !== undefined)
      .map((o) => `${o.text} → ${q.buckets[matches[o.key]]}`)
      .join(", ");
  return q.options
    .filter((o) => optionKeys.includes(o.key))
    .map((o) => o.text)
    .join(", ");
}
