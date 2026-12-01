import { api } from "@/api/client";
import type { S } from "@/api/types";

// boxes[0] = niewidziane, boxes[1..5] = pudelka Leitnera
export type LearnStats = S["Stats"];

export type LearnSession = S["SessionOut"];

// pytanie bez poprawnych odpowiedzi (sprawdza serwer)
export type PlayQuestion = S["PlayQuestion"];

export type AnswerIn = {
  questionId: string;
  optionIds?: string[];
  odp?: string;
  matches?: Record<string, number>; // dopasowanie: element -> wiadro
};

export type Feedback = S["AnswerOut"];

export const startLearning = (quizId: string, token?: string | null) =>
  api<LearnSession>("/learn/sessions", { json: { quizId, token: token || null } });

export const nextQuestion = (sessionId: string) =>
  api<{ question: PlayQuestion | null; stats: LearnStats }>(`/learn/sessions/${sessionId}/next`);

export const sendAnswer = (sessionId: string, data: AnswerIn) =>
  api<Feedback>(`/learn/sessions/${sessionId}/answer`, { json: data });

export const endLearning = (sessionId: string) =>
  api<LearnSession>(`/learn/sessions/${sessionId}/end`, { method: "POST" });

const tokenQuery = (token?: string | null) => (token ? `?token=${encodeURIComponent(token)}` : "");

export const learnProgress = (quizId: string, token?: string | null) =>
  api<LearnStats>(`/learn/quizzes/${quizId}/progress${tokenQuery(token)}`);

export const resetLearning = (quizId: string, token?: string | null) =>
  api<void>(`/learn/quizzes/${quizId}/progress${tokenQuery(token)}`, { method: "DELETE" });

// ustawienia nauki ucznia w quizie: liczba pudelek (2-10) i szansa powrotu (0,1-0,9)
export type LearnSetup = S["SetupIO"];

export const getLearnSetup = (quizId: string, token?: string | null) =>
  api<LearnSetup>(`/learn/quizzes/${quizId}/settings${tokenQuery(token)}`);

export const saveLearnSetup = (quizId: string, setup: LearnSetup, token?: string | null) =>
  api<LearnSetup>(`/learn/quizzes/${quizId}/settings${tokenQuery(token)}`, {
    method: "PUT",
    json: setup,
  });
