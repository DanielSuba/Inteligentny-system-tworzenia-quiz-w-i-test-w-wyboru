import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/api/client";
import { importQuestions, makePrompt, type PromptIn } from "@/api/external";
import type { Media } from "@/api/media";
import type { GenQuestion } from "@/api/generation";
import { GeneratedCard } from "@/components/generation/GeneratedCard";
import { ParsedMedia } from "@/components/generation/ParsedMedia";
import { ImportForm } from "@/components/external/ImportForm";
import { PromptForm } from "@/components/external/PromptForm";

vi.mock("@/api/external", async (original) => ({
  ...(await original<typeof import("@/api/external")>()),
  makePrompt: vi.fn(),
  importQuestions: vi.fn(),
}));

const form: PromptIn = {
  mode: "topic",
  documentIds: [],
  topic: "Planety",
  focus: "",
  categories: "",
  count: 10,
  types: ["single"],
  difficulty: 0,
  media: [],
  language: "pl",
};

const writeText = vi.fn();
beforeEach(() => {
  writeText.mockReset().mockResolvedValue(undefined);
  Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
  vi.mocked(makePrompt).mockReset();
});

describe("prompt do czatu", () => {
  it("tworzy i kopiuje prompt; po zmianie ustawien trzeba nowego", async () => {
    vi.mocked(makePrompt).mockResolvedValue({
      prompt: "Write 10 questions",
      tokens: 900,
      usedChunks: 0,
      totalChunks: 0,
    });
    const props = { docs: [], onChange: vi.fn(), onDocs: vi.fn() };
    const { rerender } = render(<PromptForm form={form} {...props} />);
    fireEvent.click(screen.getByRole("button", { name: "Utwórz prompt" }));
    fireEvent.click(await screen.findByRole("button", { name: "Kopiuj prompt" }));
    expect(await screen.findByText("Skopiowano")).toBeInTheDocument();
    expect(writeText).toHaveBeenCalledWith("Write 10 questions");
    rerender(<PromptForm form={{ ...form, count: 5 }} {...props} />);
    expect(screen.getByText(/Ustawienia się zmieniły/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Kopiuj prompt" })).toBeDisabled();
  });

  it("bez tematu pokazuje brak i nie pyta serwera", () => {
    render(
      <PromptForm form={{ ...form, topic: " " }} docs={[]} onChange={vi.fn()} onDocs={vi.fn()} />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Utwórz prompt" }));
    expect(screen.getByText("Wpisz temat pytań.")).toBeInTheDocument();
    expect(makePrompt).not.toHaveBeenCalled();
  });
});

describe("media w recenzji", () => {
  const url = "https://youtu.be/aaaaaaaaaaa";

  it("niedzialajacy link pokazuje powod i adres", () => {
    render(<ParsedMedia media={{ kind: "video", url, error: "notFound" }} />);
    expect(screen.getByText(/Wideo: pod tym adresem nic nie ma/)).toBeInTheDocument();
    expect(screen.getByText(url)).toBeInTheDocument();
  });

  it("dzialajacy ma tytul i fragment, odtwarzacz dopiero po kliknieciu", () => {
    const item = { id: "m", kind: "audio", source: "link", url: "https://a.pl/a.mp3" } as Media;
    const media = { kind: "audio" as const, url: item.url, title: "Hymn" };
    const { container } = render(
      <ParsedMedia media={{ ...media, item: { ...item, startS: 43, endS: 65 } }} />,
    );
    expect(screen.getByText(/Muzyka: Hymn · 0:43–1:05/)).toBeInTheDocument();
    expect(container.querySelector("audio")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Pokaż odtwarzacz" }));
    expect(container.querySelector("audio")).toHaveAttribute("src", `${item.url}#t=43,65`);
  });
});

describe("obraz z linku w przegladarce", () => {
  const item = { id: "m", kind: "image", source: "link", url: "https://a.pl/a.png" } as Media;
  const g = {
    id: "g",
    idx: 0,
    status: "pending",
    validationErrors: [],
    parsed: {
      type: "open",
      question: "Co to?",
      acceptedAnswers: ["Luwr"],
      media: { kind: "image", url: item.url, unverified: true, item },
    },
  } as unknown as GenQuestion;

  it("niewczytany obraz: ostrzezenie i przyjecie bez mediow", async () => {
    // jsdom nie pobiera obrazow, wiec blad zglaszamy sami
    class FakeImage {
      onerror: (() => void) | null = null;
      set src(_: string) {
        setTimeout(() => this.onerror?.());
      }
    }
    vi.stubGlobal("Image", FakeImage);
    const onAccept = vi.fn().mockResolvedValue(undefined);
    const onImage = vi.fn();
    render(<GeneratedCard g={g} onAccept={onAccept} onReject={vi.fn()} onImage={onImage} />);
    expect(await screen.findByText(/Obraz: nie wczytuje się/)).toBeInTheDocument();
    expect(onImage).toHaveBeenCalledWith(false);
    fireEvent.click(screen.getByRole("button", { name: "Przyjmij" }));
    expect(onAccept.mock.calls[0][0]).toMatchObject({ mediaId: null, accepted: ["Luwr"] });
    vi.unstubAllGlobals();
    await waitFor(() => expect(screen.getByRole("button", { name: "Przyjmij" })).toBeEnabled());
  });
});

describe("wczytanie odpowiedzi", () => {
  it("wczytuje plik i pokazuje bledy z numerem pytania", async () => {
    vi.mocked(importQuestions).mockRejectedValue(
      new ApiError(422, "import_invalid", {
        errors: [
          { question: 3, field: "question", code: "missing", info: "" },
          { question: null, field: "", code: "json", info: "7" },
        ],
      }),
    );
    render(
      <MemoryRouter>
        <ImportForm quizId="z" documentIds={[]} topic="" />
      </MemoryRouter>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Sprawdź i przejdź do recenzji" }));
    expect(screen.getByText("Wklej odpowiedź albo wczytaj plik.")).toBeInTheDocument();
    const file = new File(["{}"], "pytania.json", { type: "application/json" });
    file.text = () => Promise.resolve("{}");
    fireEvent.change(document.querySelector("input[type=file]")!, { target: { files: [file] } });
    await waitFor(() => expect(screen.getByLabelText("Wklej odpowiedź czatu")).toHaveValue("{}"));
    fireEvent.click(screen.getByRole("button", { name: "Sprawdź i przejdź do recenzji" }));
    expect(await screen.findByText("Pytanie 3, question: brak pola")).toBeInTheDocument();
    expect(screen.getByText(/wiersz 7/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Kopiuj błędy dla czatu" }));
    expect(writeText.mock.calls[0][0]).toMatch(/^Popraw te błędy.*\n- Pytanie 3, question/);
    expect(await screen.findByText("Skopiowano")).toBeInTheDocument();
  });
});
