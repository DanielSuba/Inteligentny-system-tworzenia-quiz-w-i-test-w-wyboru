import type { TFunction } from "i18next";
import type { ModeIssue } from "@/api/modes";

// opis braku quizu wzgledem trybu (np. "potrzeba 2 kategorii...")
export function issueText(t: TFunction, i: ModeIssue): string {
  return t(`play:issues.${i.code}`, { need: i.need ?? 0, have: i.have ?? 0, defaultValue: i.code });
}
