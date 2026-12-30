import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ParsedAnswers } from "@/components/generation/ParsedAnswers";
import { fromGenerated, validate } from "@/components/quiz/draft";
import { emptyForm, missingIn, toExperiment } from "@/components/research/form";
import { rowsFor, toRating } from "@/components/research/rubric";
import { RubricForm } from "@/components/research/RubricForm";
import en from "@/locales/en/research.json";
import pl from "@/locales/pl/research.json";

const press = (key: string) => fireEvent.keyDown(window, { key });

describe("slepa ocena", () => {
  it("cala ocena z klawiatury i zapis Enterem", () => {
    const onSave = vi.fn();
    render(<RubricForm rows={rowsFor(true)} busy={false} onSave={onSave} />);
    press("5");
    press("Enter"); // niepelna ocena sie nie zapisuje
    expect(onSave).not.toHaveBeenCalled();
    for (const k of ["4", "2", "3", "1", "5", "4", "1"]) press(k);
    press("Enter");
    expect(onSave).toHaveBeenCalledWith({
      correctness: 5,
      sourceFidelity: 4,
      unambiguous: false,
      distractors: 3,
      bloom: "remember",
      language: 5,
      value: 4,
      decision: "accept",
    });
  });

  it("strzalka cofa do poprzedniej oceny, a potem wraca do pustej", () => {
    render(<RubricForm rows={rowsFor(false)} busy={false} onSave={vi.fn()} />);
    press("5");
    press("ArrowUp");
    press("2");
    press("3");
    const row = (name: string) => screen.getByRole("group", { name });
    expect(row("Poprawność").querySelector("[aria-pressed=true]")).toHaveTextContent("2");
    expect(row("Zgodność ze źródłem").querySelector("[aria-pressed=true]")).toHaveTextContent("3");
    expect(screen.queryByRole("group", { name: "Błędne odpowiedzi" })).toBeNull();
  });

  it("bez blednych opcji wysyla 0 (nie dotyczy)", () => {
    expect(toRating("q1", { correctness: 5 }, 1200.4)).toMatchObject({
      distractors: 0,
      durationMs: 1200,
    });
  });
});

describe("nowy eksperyment", () => {
  it("sklada zrodla z materialow i tematow", () => {
    const form = {
      ...emptyForm,
      name: " Test ",
      docIds: ["d1"],
      topics: "Fotosynteza\n\nFotosynteza\nPhotosynthesis",
      languages: { Photosynthesis: "en" as const },
      critic: { provider: "lmstudio", model: "x" },
      models: [{ provider: "lmstudio", model: "a" }],
    };
    const out = toExperiment(form);
    expect(out.sources).toEqual([
      { kind: "material", documentId: "d1", language: "pl" },
      { kind: "topic", topic: "Fotosynteza", language: "pl" },
      { kind: "topic", topic: "Photosynthesis", language: "en" },
    ]);
    expect(out.critic).toBeNull(); // krytyk tylko przy strategii z krytykiem
    expect(missingIn(form)).toEqual([]);
    expect(missingIn(emptyForm)).toEqual(["name", "sources", "models"]);
    expect(
      missingIn({ ...form, count: 50, repetitions: 5, models: Array(6).fill(form.models[0]) }),
    ).toContain("tooBig");
  });
});

describe("dopasowanie od modelu", () => {
  const p = {
    question: "Dopasuj",
    type: "match" as const,
    buckets: ["Rośliny", "Zwierzęta"],
    options: [
      { text: "Dąb", bucket: "rośliny " },
      { text: "Wilk", bucket: "Zwierzęta" },
      { text: "Granit", bucket: "" },
    ],
  };

  it("nazwy grup staja sie numerami wiader", () => {
    const d = fromGenerated(p);
    expect(d.options.map((o) => o.bucket)).toEqual([0, 1, null]);
    expect(validate(d)).toBeNull();
  });

  it("pokazuje elementy w grupach i pulapki osobno", () => {
    render(<ParsedAnswers p={p} />);
    expect(screen.getByText("Rośliny").nextSibling).toHaveTextContent("Dąb");
    expect(screen.getByText("Bez grupy").nextSibling).toHaveTextContent("Granit");
  });
});

it("oba jezyki maja te same teksty", () => {
  const keys = (o: object, at = ""): string[] =>
    Object.entries(o).flatMap(([k, v]) =>
      typeof v === "object" ? keys(v, `${at}${k}.`) : [`${at}${k}`],
    );
  expect(keys(en)).toEqual(keys(pl));
});
