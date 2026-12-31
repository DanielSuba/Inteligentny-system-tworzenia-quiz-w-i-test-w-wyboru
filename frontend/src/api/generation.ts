import { api } from "@/api/client";
import type { Media, MediaKind } from "@/api/media";
import type { Question, QuestionIn, QType } from "@/api/quizzes";
import type { S } from "@/api/types";

export type SourceDoc = S["DocOut"];

export type JobIn = {
  quizId: string;
  provider: string;
  model: string;
  strategy: S["JobIn"]["strategy"];
  critic: { provider: string; model: string } | null; // null = ten sam model
  rounds: number;
  mode: "material" | "topic";
  documentIds: string[];
  topic: string;
  focus: string;
  count: number;
  types: QType[];
  difficulty: number;
  language: "pl" | "en";
  temperature: number;
};

// link do mediow od czatu, sprawdzony przy wczytaniu; item jest, gdy link dziala
export type GenMedia = {
  kind: MediaKind;
  url: string;
  title?: string;
  error?: string | null;
  unverified?: boolean; // serwis nie wpuscil serwera, link sprawdza przegladarka
  item?: Media;
};

// pytanie w formacie zwracanym przez model
export type GenParsed = {
  question: string;
  type: QType;
  options?: { text: string; isCorrect?: boolean; bucket?: string | null }[];
  buckets?: string[]; // dopasowanie: elementy wskazuja grupe nazwa ("" = pulapka)
  acceptedAnswers?: string[];
  explanation?: string;
  sourceQuote?: string;
  difficulty?: number;
  bloomLevel?: string;
  topic?: string;
  category?: string; // tylko pytania z pliku
  media?: GenMedia; // tylko pytania z pliku
};

// parsed: pytanie od modelu (backend zwraca je jako ogolny slownik)
export type GenQuestion = Omit<S["GenQuestionOut"], "parsed"> & { parsed: GenParsed };

export type Job = Omit<S["JobOut"], "questions"> & { questions: GenQuestion[] };

// materialy
export const listSources = () => api<SourceDoc[]>("/sources");
export function uploadSource(file: File) {
  const form = new FormData();
  form.append("file", file);
  return api<SourceDoc>("/sources/upload", { form });
}
export const addSourceUrl = (url: string) => api<SourceDoc>("/sources/url", { json: { url } });
export const deleteSource = (id: string) => api<void>(`/sources/${id}`, { method: "DELETE" });

// generowanie
export const estimate = (data: JobIn) =>
  api<{ tokensIn: number; tokensOut: number; costUsd: number | null }>("/generation/estimate", {
    json: data,
  });
export const startJob = (data: JobIn) => api<Job>("/generation/jobs", { json: data });
export const getJob = (id: string) => api<Job>(`/generation/jobs/${id}`);
export const listJobs = (quizId: string) => api<Job[]>(`/generation/jobs?quizId=${quizId}`);

// recenzja
export const acceptGenerated = (id: string, edited?: QuestionIn) =>
  api<Question>(`/generated/${id}/accept`, edited ? { json: edited } : { method: "POST" });
export const rejectGenerated = (id: string) =>
  api<void>(`/generated/${id}/reject`, { method: "POST" });
export const regenerate = (id: string) =>
  api<GenQuestion>(`/generated/${id}/regenerate`, { method: "POST" });
// images: ktore obrazy z linkow wczytaly sie w przegladarce
export const acceptAll = (jobId: string, images: Record<string, boolean> = {}) =>
  api<{ accepted: number; skipped: number }>(`/generation/jobs/${jobId}/accept-all`, {
    json: { images },
  });
