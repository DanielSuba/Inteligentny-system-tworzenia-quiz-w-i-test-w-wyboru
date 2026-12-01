// dopasowanie jako tekst: "element → wiadro, ..." (pulapki pominiete)
export function matchText(
  items: { id: string; text: string | null }[],
  buckets: string[],
  correct: Record<string, number>,
): string {
  return items
    .filter((it) => correct[it.id] !== undefined)
    .map((it) => `${it.text} → ${buckets[correct[it.id]]}`)
    .join(", ");
}
