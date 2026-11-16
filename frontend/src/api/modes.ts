import { api } from "@/api/client";
import type { Quiz } from "@/api/quizzes";

// brak quizu wzgledem trybu (code = klucz tlumaczenia w play:issues)
export type ModeIssue = { code: string; need: number | null; have: number | null };

// stan trybu dla quizu: mozliwy (regula), wylaczony przez autora, dostepny
export type ModeStatus = {
  id: string;
  ready: boolean; // false = tryb "wkrotce"
  possible: boolean;
  disabled: boolean;
  available: boolean;
  issues: ModeIssue[];
};

export type Mode = { id: string; ready: boolean };

export const listModes = () => api<Mode[]>("/modes");

export function playableQuizzes(modeId: string, q = "") {
  const params = new URLSearchParams();
  if (q) params.set("q", q);
  return api<{ quizzes: Quiz[]; hidden: number }>(`/play/${modeId}/quizzes?${params}`);
}

// adres strony trybu z wybranym quizem (link udostepniania przekazuje token)
export function playUrl(modeId: string, quizId: string, token?: string | null) {
  const q = token ? `?token=${encodeURIComponent(token)}` : "";
  return `/play/${modeId}/${quizId}${q}`;
}
