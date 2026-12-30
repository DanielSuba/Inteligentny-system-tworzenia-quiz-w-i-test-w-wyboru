import { describe, expect, it } from "vitest";
import type { JobIn } from "@/api/generation";
import { missingFields } from "@/components/generation/validate";
import { tokenFromLink } from "@/lib/shareLink";

const form: JobIn = {
  quizId: "q",
  provider: "lmstudio",
  model: "m",
  strategy: "few_shot",
  critic: null,
  rounds: 1,
  mode: "material",
  documentIds: [],
  topic: "",
  focus: "",
  count: 10,
  types: ["single"],
  difficulty: 0,
  language: "pl",
  temperature: 0.7,
};

describe("formularz generowania", () => {
  it("wskazuje brakujace pola w kolejnosci na stronie", () => {
    expect(missingFields(form)).toEqual(["docs"]);
    expect(missingFields({ ...form, model: "" })).toEqual(["docs", "model"]);
    expect(missingFields({ ...form, mode: "topic", topic: "  " })).toEqual(["topic"]);
    expect(missingFields({ ...form, documentIds: ["d1"] })).toEqual([]);
  });
});

describe("link udostepniania", () => {
  it("czyta token z linku albo samego tokenu", () => {
    expect(tokenFromLink("http://localhost:5173/share/6p25BxiHrUhrqFqM")).toBe("6p25BxiHrUhrqFqM");
    expect(tokenFromLink(" 6p25BxiHrUhrqFqM/ ")).toBe("6p25BxiHrUhrqFqM");
    expect(tokenFromLink("abc")).toBeNull();
  });
});
