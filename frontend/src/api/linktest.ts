import { api } from "@/api/client";
import type { S } from "@/api/types";

export type QuizTest = S["TestOut"];
export type TestAnalysis = S["AnalysisOut"];
export type TestInfo = S["TestInfo"];
export type AttemptState = S["AttemptState"];
export type TestResult = S["TestResult"];

// @@@@@@@@@@@@@@ Autor @@@@@@@@@@@@@@

export const listTests = (quizId: string) => api<QuizTest[]>(`/quizzes/${quizId}/tests`);
export const createTest = (quizId: string, data: { title?: string; showAnswers?: boolean }) =>
  api<QuizTest>(`/quizzes/${quizId}/tests`, { json: data });
export const updateTest = (
  id: string,
  data: { status?: "open" | "closed"; showAnswers?: boolean },
) => api<QuizTest>(`/tests/${id}`, { method: "PATCH", json: data });
export const deleteTest = (id: string) => api<void>(`/tests/${id}`, { method: "DELETE" });
export const deleteTestData = (id: string) =>
  api<void>(`/tests/${id}/attempts`, { method: "DELETE" });
export const getAnalysis = (id: string) => api<TestAnalysis>(`/tests/${id}/analysis`);
export const exportUrl = (id: string) => `/api/tests/${id}/export.csv`;
export const testLink = (token: string) => `${window.location.origin}/test/${token}`;

// @@@@@@@@@@@@@@ Uczestnik @@@@@@@@@@@@@@

const head = (attempt: string) => ({ headers: { "X-Attempt-Token": attempt } });

export const getTestInfo = (token: string) => api<TestInfo>(`/test/${token}`);
export const startAttempt = (token: string, nickname: string) =>
  api<AttemptState & { attemptToken: string }>(`/test/${token}/attempts`, {
    json: { nickname, consent: true },
  });
export const getAttempt = (token: string, attempt: string) =>
  api<AttemptState>(`/test/${token}/attempt`, head(attempt));
export const answerTest = (
  token: string,
  attempt: string,
  data: { questionId: string; optionIds?: string[]; odp?: string },
) => api<AttemptState>(`/test/${token}/attempt/answer`, { json: data, ...head(attempt) });

// token podejscia w przegladarce: powrot do tego samego podejscia po odswiezeniu
const key = (token: string) => `apocrypha-test-${token}`;
export function savedAttempt(token: string): string | null {
  try {
    return localStorage.getItem(key(token));
  } catch {
    return null;
  }
}
export function saveAttempt(token: string, attempt: string | null) {
  try {
    if (attempt) localStorage.setItem(key(token), attempt);
    else localStorage.removeItem(key(token));
  } catch {
    // brak dostepu do localStorage (tryb prywatny): podejscie dziala do odswiezenia strony
  }
}
