import { api } from "@/api/client";
import type { S } from "@/api/types";

export type QType = "single" | "multi" | "true_false" | "open" | "match";
export type Scoring = "all" | "penalty" | "perItem";
export type Visibility = "public" | "unlisted" | "friends" | "private";
export type Lang = "pl" | "en";

// opcja odpowiedzi; przy dopasowaniu element z numerem wiadra (null = pulapka)
export type Option = { id?: string; text: string; isCorrect: boolean; bucket?: number | null };

export type Question = S["QuestionOut"];

// dane wysylane przy zapisie pytania
export type QuestionIn = S["QuestionIn"];

export type Quiz = S["QuizOut"];

// pelne pytania: tylko wlasciciel (edytor)
export type QuizDetail = Quiz & { questions: Question[] };

// pytanie gracza: bez poprawnych odpowiedzi, wyjasnienia i cytatu (sprawdza serwer)
export type PlayerQuestion = S["PlayerQuestionOut"];

// quiz do grania i podgladu (wlasciciel tez dostaje tu pelne pytania, ale ich nie uzywamy)
export type QuizView = Quiz & { questions: PlayerQuestion[] };

// wynik sprawdzenia odpowiedzi na serwerze: dopiero teraz poprawne opcje i wyjasnienie
export type CheckResult = S["CheckOut"];

export type QuizIn = {
  title: string;
  description?: string;
  language?: Lang;
  visibility?: Visibility;
  tags?: string[];
  disabledModes?: string[];
};

export function listQuizzes(q = "", visibility = "") {
  const params = new URLSearchParams();
  if (q) params.set("q", q);
  if (visibility) params.set("visibility", visibility);
  return api<Quiz[]>(`/quizzes?${params}`);
}

export const createQuiz = (data: QuizIn) => api<QuizDetail>("/quizzes", { json: data });
export const getQuiz = (id: string) => api<QuizDetail>(`/quizzes/${id}`);
export const getShared = (token: string) => api<QuizView>(`/shared/${token}`);
export const getQuizView = (id: string) => api<QuizView>(`/quizzes/${id}`);
export const updateQuiz = (id: string, data: Partial<QuizIn>) =>
  api<QuizDetail>(`/quizzes/${id}`, { method: "PATCH", json: data });
export const deleteQuiz = (id: string) => api<void>(`/quizzes/${id}`, { method: "DELETE" });
// pusty quiz zostaje (przestaje byc szkicem usuwanym po 24 h)
export const keepQuiz = (id: string) => api<QuizDetail>(`/quizzes/${id}/keep`, { method: "POST" });
export const newShareToken = (id: string) =>
  api<QuizDetail>(`/quizzes/${id}/share-token`, { method: "POST" });
export const reorderQuestions = (id: string, ids: string[]) =>
  api<QuizDetail>(`/quizzes/${id}/order`, { method: "PUT", json: { ids } });

export const addQuestion = (quizId: string, data: QuestionIn) =>
  api<Question>(`/quizzes/${quizId}/questions`, { json: data });
export const updateQuestion = (id: string, data: QuestionIn) =>
  api<Question>(`/questions/${id}`, { method: "PUT", json: data });
export const deleteQuestion = (id: string) => api<void>(`/questions/${id}`, { method: "DELETE" });
export const duplicateQuestion = (id: string) =>
  api<Question>(`/questions/${id}/duplicate`, { method: "POST" });

// sprawdzenie odpowiedzi na serwerze: wybrane opcje albo tekst (token = podglad z linku)
export function checkAnswer(
  id: string,
  answer: { optionIds?: string[]; odp?: string; matches?: Record<string, number> },
  token?: string,
) {
  const query = token ? `?token=${encodeURIComponent(token)}` : "";
  return api<CheckResult>(`/questions/${id}/check${query}`, { json: answer });
}
