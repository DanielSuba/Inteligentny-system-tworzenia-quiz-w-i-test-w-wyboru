import type { ExperimentIn } from "@/api/research";
import type { SourceDoc } from "@/api/generation";

export type Lang = "pl" | "en";

// formularz: materialy i tematy osobno, kazde zrodlo z wlasnym jezykiem
export type Form = Omit<ExperimentIn, "sources"> & {
  docIds: string[];
  topics: string; // jeden temat w wierszu
  languages: Record<string, Lang>; // id materialu albo temat -> jezyk (domyslnie pl)
};

export const emptyForm: Form = {
  name: "",
  description: "",
  docIds: [],
  topics: "",
  languages: {},
  models: [],
  strategies: ["few_shot", "zero_shot"],
  count: 10,
  repetitions: 1,
  types: ["single"],
  difficulty: 0,
  temperature: 0.7,
  critic: null,
  rounds: 1,
};

export const topicsOf = (f: Form) => [
  ...new Set(
    f.topics
      .split("\n")
      .map((x) => x.trim().slice(0, 300))
      .filter(Boolean),
  ),
];

// zrodla do pokazania na liscie: klucz jezyka i nazwa
export function sourceRows(f: Form, docs: SourceDoc[]): { key: string; name: string }[] {
  return [
    ...f.docIds.map((id) => ({ key: id, name: docs.find((d) => d.id === id)?.name ?? id })),
    ...topicsOf(f).map((topic) => ({ key: topic, name: topic })),
  ];
}

export function toExperiment(f: Form): ExperimentIn {
  const { docIds, topics: _topics, languages, ...rest } = f;
  void _topics;
  const language = (key: string) => languages[key] ?? "pl";
  return {
    ...rest,
    name: f.name.trim(),
    critic: f.strategies.includes("critic") ? f.critic : null,
    sources: [
      ...docIds.map((id) => ({
        kind: "material" as const,
        documentId: id,
        language: language(id),
      })),
      ...topicsOf(f).map((topic) => ({
        kind: "topic" as const,
        topic,
        language: language(topic),
      })),
    ],
  };
}

export type Missing = "name" | "sources" | "tooMany" | "models" | "strategies" | "tooBig";

// czego brakuje, zeby utworzyc eksperyment (limity takie same jak na serwerze)
export function missingIn(f: Form): Missing[] {
  const out: Missing[] = [];
  const sources = f.docIds.length + topicsOf(f).length;
  const jobs = sources * f.models.length * f.strategies.length * f.repetitions;
  if (!f.name.trim()) out.push("name");
  if (!sources) out.push("sources");
  if (sources > 10) out.push("tooMany");
  if (!f.models.length) out.push("models");
  if (!f.strategies.length) out.push("strategies");
  if (jobs > 400 || jobs * f.count > 4000) out.push("tooBig");
  return out;
}
