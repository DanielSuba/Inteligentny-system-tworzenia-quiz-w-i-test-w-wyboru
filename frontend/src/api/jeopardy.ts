import { api } from "@/api/client";
import type { S } from "@/api/types";

export type JeopardyView = S["JeopardyView"];
export type JeopardySettings = S["JeopardySettings"];
export type JeopardyMove = S["JeopardyMove"];
export type JeopardyCommand = S["JeopardyCommand"];
export type BoardDraft = S["BoardDraft"];
export type BoardCategory = S["DraftCategory"];
export type BoardTopic = S["BoardTopic"];
export type BoardQuestion = S["BoardQuestion"];

// plansza do ulozenia; fresh = od nowa z kategorii i trudnosci pytan
export function getBoard(quizId: string, token: string | null, fresh = false) {
  const q = new URLSearchParams();
  if (token) q.set("token", token);
  if (fresh) q.set("fresh", "true");
  return api<BoardDraft>(`/jeopardy/${quizId}/board?${q}`);
}

export const createJeopardy = (data: {
  quizId: string;
  token: string | null;
  settings: JeopardySettings;
  board: { categories: BoardCategory[] };
}) => api<S["GameCreated"]>("/jeopardy/games", { json: data });
