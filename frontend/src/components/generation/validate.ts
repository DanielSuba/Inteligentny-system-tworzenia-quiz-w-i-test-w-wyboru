import type { JobIn } from "@/api/generation";

export type GenField = "model" | "docs" | "topic";

// brakujace pola formularza generowania, w kolejnosci na stronie
export function missingFields(form: JobIn): GenField[] {
  const out: GenField[] = [];
  if (form.mode === "material" && form.documentIds.length === 0) out.push("docs");
  if (form.mode === "topic" && !form.topic.trim()) out.push("topic");
  if (!form.model) out.push("model");
  return out;
}

// przewija do pierwszego brakujacego pola i ustawia na nim fokus
export function showField(field: GenField) {
  const el = document.getElementById(`gen-${field}`);
  el?.scrollIntoView({ block: "center", behavior: "smooth" });
  const focusable = el?.matches("input,select,textarea")
    ? el
    : el?.querySelector<HTMLElement>("input,select,textarea,button");
  (focusable as HTMLElement | null | undefined)?.focus({ preventScroll: true });
}
