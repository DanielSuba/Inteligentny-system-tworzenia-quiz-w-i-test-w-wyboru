import { api } from "@/api/client";
import type { GenParsed } from "@/api/generation";
import type { QuestionIn, QType } from "@/api/quizzes";
import type { S } from "@/api/types";

export type ModelRef = { provider: string; model: string };
export type Strategy = S["ExperimentIn"]["strategies"][number];
export type SourceIn = {
  kind: "material" | "topic";
  documentId?: string | null;
  topic?: string;
  language: "pl" | "en";
};
export type ExperimentIn = {
  name: string;
  description: string;
  sources: SourceIn[];
  models: ModelRef[];
  strategies: Strategy[];
  count: number;
  repetitions: number;
  types: QType[];
  difficulty: number;
  temperature: number;
  critic: ModelRef | null;
  rounds: number;
};
export type Experiment = S["ExperimentOut"];
export type Estimate = S["ExperimentEstimate"];
// config: to, co wyslano przy tworzeniu (backend zwraca ogolny slownik)
export type ExperimentDetail = Omit<S["ExperimentDetail"], "config"> & {
  config: Omit<ExperimentIn, "name" | "description" | "sources">;
};
export type Results = S["ResultsOut"];
export type ResultRow = S["ResultRow"];
export type Agreement = S["Agreement"];
export type ErrorType = S["ControlIn"]["errorType"];
export type Control = Omit<S["ControlOut"], "parsed"> & { parsed: GenParsed };
export type BlindQuestion = Omit<S["BlindQuestion"], "options" | "type"> & {
  type: QType;
  options: NonNullable<GenParsed["options"]>;
};
export type RatingState = Omit<S["RatingState"], "question"> & { question: BlindQuestion | null };
export type RatingIn = S["RatingIn"];

const at = (id: string) => `/experiments/${id}`;

// @@@@@@@@@@@@@@ Eksperyment @@@@@@@@@@@@@

export const listExperiments = () => api<Experiment[]>("/experiments");
export const getExperiment = (id: string) => api<ExperimentDetail>(at(id));
export const estimateExperiment = (json: ExperimentIn) =>
  api<Estimate>("/experiments/estimate", { json });
export const createExperiment = (json: ExperimentIn) =>
  api<ExperimentDetail>("/experiments", { json });
export const deleteExperiment = (id: string) => api<void>(at(id), { method: "DELETE" });
export const control = (id: string, action: "start" | "pause" | "retry") =>
  api<ExperimentDetail>(`${at(id)}/${action}`, { method: "POST" });

// @@@@@@@@@@ Sedzia i kontrole @@@@@@@@@@@

export const startJudge = (id: string, judges: ModelRef[]) =>
  api<ExperimentDetail>(`${at(id)}/judge`, { json: { judges } });
export const listControls = (id: string) => api<Control[]>(`${at(id)}/controls`);
export const autoControls = (id: string, count: number) =>
  api<Control[]>(`${at(id)}/controls/auto`, { json: { count } });
export const addControl = (
  id: string,
  json: { sourceKey: string; errorType: ErrorType; note: string; question: QuestionIn },
) => api<Control>(`${at(id)}/controls`, { json });
export const deleteControl = (id: string, controlId: string) =>
  api<void>(`${at(id)}/controls/${controlId}`, { method: "DELETE" });

// @@@@@@@@@@@@@ Ocena i wyniki @@@@@@@@@@@

export const drawSample = (id: string, size: number, repeat: number) =>
  api<ExperimentDetail>(`${at(id)}/sample`, { json: { size, repeat } });
export const getRating = (id: string) => api<RatingState>(`${at(id)}/rating`);
export const sendRating = (id: string, json: RatingIn) =>
  api<RatingState>(`${at(id)}/rating`, { json });
export const getResults = (id: string) => api<Results>(`${at(id)}/results`);
export const quizFrom = (id: string, json: S["QuizFromIn"]) =>
  api<S["QuizFromOut"]>(`${at(id)}/quiz`, { json });
export const csvUrl = (id: string, kind: "questions" | "calls" | "controls") =>
  `/api${at(id)}/export/${kind}.csv`;
