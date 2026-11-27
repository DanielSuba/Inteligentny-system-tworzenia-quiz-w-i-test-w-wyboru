import { api } from "@/api/client";
import type { S } from "@/api/types";

// typy gry generowane z modeli Pydantic (zdarzenia opisane w Info/realtime-events.md)
export type GameSettings = S["GameSettings"];
export type GameView = S["GameView"];
export type GameInfo = S["GameInfo"];
export type AnswerEvent = S["AnswerEvent"];
export type HostEvent = S["HostEvent"];

export const createGame = (data: {
  quizId: string;
  settings: Partial<GameSettings>;
  token?: string | null;
}) => api<S["GameCreated"]>("/games", { json: { mode: "kahoot", ...data } });

export const getGameInfo = (code: string) => api<GameInfo>(`/games/${code}`);

export const joinGame = (code: string, nickname: string) =>
  api<S["JoinOut"]>(`/games/${code}/join`, { json: { nickname } });

export const qrUrl = (code: string) => `/api/games/${code}/qr.svg`;
export const joinLink = (code: string) => `${window.location.origin}/join/${code}`;

// token gracza w przegladarce (per gra): powrot po zamknieciu karty
const key = (code: string) => `apocrypha-game-${code}`;
export function savedPlayer(code: string): string | null {
  try {
    return localStorage.getItem(key(code));
  } catch {
    return null;
  }
}
export function savePlayer(code: string, token: string | null) {
  try {
    if (token) localStorage.setItem(key(code), token);
    else localStorage.removeItem(key(code));
  } catch {
    // brak localStorage: gracz dziala do odswiezenia strony
  }
}
