import { api, ApiError } from "@/api/client";
import type { Job } from "@/api/generation";
import type { MediaKind } from "@/api/media";
import type { QType } from "@/api/quizzes";
import type { S } from "@/api/types";

export type PromptIn = {
  mode: "material" | "topic";
  documentIds: string[];
  topic: string;
  focus: string;
  categories: string;
  count: number;
  types: QType[];
  difficulty: number;
  media: MediaKind[];
  language: "pl" | "en";
};
export type PromptOut = S["PromptOut"];
export type FileError = S["FileError"];

export const makePrompt = (data: PromptIn) => api<PromptOut>("/external/prompt", { json: data });
export const getFormat = () => api<S["FormatOut"]>("/external/format");

export const importQuestions = (data: {
  quizId: string;
  text: string;
  model: string;
  documentIds: string[];
  topic: string;
}) => api<Job>("/external/import", { json: data });

// lista bledow w pliku albo null, gdy to inny blad
export function fileErrors(e: unknown): FileError[] | null {
  if (!(e instanceof ApiError) || e.code !== "import_invalid") return null;
  return (e.data as { errors: FileError[] }).errors;
}
