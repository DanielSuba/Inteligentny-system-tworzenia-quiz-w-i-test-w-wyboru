import { api } from "@/api/client";
import type { Quiz } from "@/api/quizzes";
import type { S } from "@/api/types";

// brak quizu wzgledem trybu (code = klucz tlumaczenia w play:issues)
export type ModeIssue = S["IssueOut"];

// stan trybu dla quizu: mozliwy (regula), wylaczony przez autora, dostepny
export type ModeStatus = S["ModeStatus"];

export type Mode = S["ModeOut"];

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
