import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { JeopardyView } from "@/api/jeopardy";
import { playableQuizzes } from "@/api/modes";
import { AnswerPad } from "@/modes/jeopardy/AnswerPad";
import { Board } from "@/modes/jeopardy/Board";
import { BoardEditor } from "@/modes/jeopardy/BoardEditor";
import { DEFAULTS } from "@/modes/jeopardy/commands";
import { JudgePanel } from "@/modes/jeopardy/JudgePanel";
import {
  boardError,
  moveTile,
  shiftTile,
  toggleTopic,
  topicOn,
  unused,
} from "@/modes/jeopardy/layout";
import { SettingsForm } from "@/modes/jeopardy/SettingsForm";
import { TopicPicker } from "@/modes/jeopardy/TopicPicker";

vi.mock("@/api/modes", () => ({ playableQuizzes: vi.fn() }));

const seat = (id: string, move = "none") => ({
  id,
  nickname: id,
  score: 0,
  rank: 1,
  connected: true,
  isHost: false,
  move,
});

const view = (extra: object = {}): JeopardyView =>
  ({
    code: "123456",
    mode: "jeopardy",
    phase: "question",
    settings: DEFAULTS,
    answerMode: "pass",
    categories: [
      {
        name: "Chemia",
        tiles: [
          { key: "q0", value: 100, done: true },
          { key: "q1", value: 200, done: false },
        ],
      },
    ],
    players: [seat("ola"), seat("jan")],
    turnId: "ola",
    mainId: "ola",
    question: {
      key: "q1",
      index: 1,
      type: "single",
      text: "Pytanie?",
      media: null,
      options: [
        { key: "o0", text: "Tak" },
        { key: "o1", text: "Nie" },
      ],
      buckets: [],
      timeLimitS: 0,
    },
    value: 200,
    reveal: null,
    results: [],
    me: { id: "jan", move: "none", answer: null },
    host: null,
    ...extra,
  }) as unknown as JeopardyView;

describe("ukladanie planszy", () => {
  const cats = [
    {
      name: "A",
      tiles: [
        { questionId: "1", value: 100 },
        { questionId: "2", value: 200 },
      ],
    },
    { name: "B", tiles: [{ questionId: "3", value: 300 }] },
  ];

  it("przenosi, zamienia i zdejmuje pytania", () => {
    const moved = moveTile(cats, "1", 1);
    expect(moved[0].tiles).toHaveLength(1);
    expect(moved[1].tiles[1]).toEqual({ questionId: "1", value: 400 });
    // zamiana: wartosci zostaja na polach
    expect(shiftTile(cats, 0, 0, 1)[0].tiles).toEqual([
      { questionId: "2", value: 100 },
      { questionId: "1", value: 200 },
    ]);
    const off = moveTile(cats, "3", null);
    expect(unused(off, [{ id: "1" }, { id: "3" }])).toEqual([{ id: "3" }]);
    expect(boardError(off)).toBe("emptyCategory");
    expect(boardError(cats)).toBeNull();
    expect(boardError(cats.slice(0, 1))).toBeNull();
    expect(boardError([])).toBe("fewCategories");
    expect(boardError([{ ...cats[0], name: " " }, cats[1]])).toBe("noName");
  });

  it("tematy: zaznaczenie dodaje kategorie, odznaczenie ja zdejmuje", () => {
    const topic = (name: string, ids: string[]) => ({
      id: name,
      quizId: "z",
      quizTitle: "Quiz",
      name,
      questionIds: ids,
      categories: [{ name, tiles: ids.map((questionId) => ({ questionId, value: 100 })) }],
    });
    const a = topic("A", ["1", "2"]);
    const c = topic("C", ["7", "8"]);
    expect(topicOn(cats, a)).toBe(true);
    expect(topicOn(cats, c)).toBe(false);
    expect(toggleTopic(cats, c)[2]).toEqual(c.categories[0]);
    expect(toggleTopic(toggleTopic(cats, c), c)).toEqual(cats);
    expect(toggleTopic(cats, a)).toEqual([cats[1]]);
    // duzy temat: kilka kategorii, najwyzej tyle, ile sie zmiesci
    const big = { ...c, categories: Array.from({ length: 6 }, () => c.categories[0]) };
    expect(toggleTopic(cats, big)).toHaveLength(6);
    // pelna plansza: nic sie nie dodaje
    const full = Array.from({ length: 6 }, (_, i) => ({ name: `K${i}`, tiles: [] }));
    expect(toggleTopic(full, c)).toBe(full);
  });

  it("wybor tematow: dodaje kategorie z innego quizu", async () => {
    vi.mocked(playableQuizzes).mockResolvedValue({
      quizzes: [
        { id: "z", title: "Pierwszy" },
        { id: "y", title: "Drugi" },
      ] as never,
      hidden: 0,
    });
    const topics = [
      {
        id: "z:0",
        quizId: "z",
        quizTitle: "Pierwszy",
        name: "Chemia",
        questionIds: ["9"],
        categories: [{ name: "Chemia", tiles: [] }],
      },
    ];
    const onAddQuiz = vi.fn().mockResolvedValue(undefined);
    const onChange = vi.fn();
    render(<TopicPicker cats={cats} topics={topics} onChange={onChange} onAddQuiz={onAddQuiz} />);
    fireEvent.click(screen.getByRole("checkbox", { name: /Chemia/ }));
    expect(onChange.mock.calls[0][0][2].name).toBe("Chemia");
    fireEvent.click(screen.getByRole("button", { name: "Dodaj tematy z innego quizu" }));
    fireEvent.click(await screen.findByRole("button", { name: /Drugi/ }));
    expect(onAddQuiz).toHaveBeenCalledWith("y");
    // quiz juz dodany nie wraca na liste
    expect(screen.queryByRole("button", { name: /Pierwszy/ })).toBeNull();
  });

  it("edytor: zmiana wartosci i przeniesienie z listy", () => {
    const onChange = vi.fn();
    const questions = ["1", "2", "3", "4"].map((id) => ({
      id,
      quizId: "z",
      text: `P${id}`,
      type: "open" as const,
      difficulty: 1,
    }));
    render(
      <BoardEditor cats={cats} questions={questions} showErrors={false} onChange={onChange} />,
    );
    fireEvent.change(screen.getAllByLabelText("Wartość")[0], { target: { value: "500" } });
    expect(onChange.mock.calls[0][0][0].tiles[0].value).toBe(500);
    // P4 jest poza plansza
    fireEvent.change(screen.getAllByLabelText("Przenieś do")[3], { target: { value: "1" } });
    expect(onChange.mock.calls[1][0][1].tiles[1].questionId).toBe("4");
  });
});

describe("gra", () => {
  it("plansza: tylko wolne pola i tylko w swojej kolejce", () => {
    const onPick = vi.fn();
    const { rerender } = render(<Board view={view()} onPick={onPick} />);
    expect(screen.getByRole("button", { name: "Chemia za 100, rozegrane" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Chemia za 200" }));
    expect(onPick).toHaveBeenCalledWith("q1");
    rerender(<Board view={view()} />);
    expect(screen.getByRole("button", { name: "Chemia za 200" })).toBeDisabled();
  });

  it("gracz odpowiada, rezygnuje i zmienia odpowiedz", () => {
    const move = vi.fn().mockResolvedValue(undefined);
    const { rerender } = render(<AnswerPad view={view()} move={move} />);
    fireEvent.click(screen.getByRole("button", { name: "Tak" }));
    expect(move).toHaveBeenLastCalledWith(
      "answer",
      "q1",
      expect.objectContaining({ optionKeys: ["o0"] }),
    );
    fireEvent.click(screen.getByRole("button", { name: "Nie odpowiadam" }));
    expect(move).toHaveBeenLastCalledWith("pass", "q1", {});
    const answer = { questionKey: "q1", optionKeys: ["o0"], odp: "", matches: {} };
    rerender(
      <AnswerPad view={view({ me: { id: "jan", move: "answered", answer } })} move={move} />,
    );
    expect(screen.getByText("Tak")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Zmień odpowiedź" }));
    expect(screen.getByRole("button", { name: "Nie" })).toBeInTheDocument();
  });

  it("tryb Odpowiadam: najpierw zgloszenie, wybierajacy bez zgloszenia", () => {
    const move = vi.fn().mockResolvedValue(undefined);
    const { rerender } = render(<AnswerPad view={view({ answerMode: "optIn" })} move={move} />);
    expect(screen.queryByRole("button", { name: "Tak" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Odpowiadam" }));
    expect(move).toHaveBeenCalledWith("optIn", "q1");
    const main = view({ answerMode: "optIn", me: { id: "ola", move: "none", answer: null } });
    rerender(<AnswerPad view={main} move={move} />);
    expect(screen.getByRole("button", { name: "Tak" })).toBeInTheDocument();
  });

  it("ocena: dobrze/zle i punkty reczne", () => {
    const command = vi.fn().mockResolvedValue(undefined);
    const rows = [
      { playerId: "ola", nickname: "ola", isMain: true, odp: "Nie", correct: false, points: -200 },
    ];
    const v = view({ phase: "judging", host: { ready: true, rows, minus: 200 } });
    render(<JudgePanel view={v} command={command} />);
    expect(screen.getByRole("button", { name: "−200" })).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(screen.getByRole("button", { name: "Dobrze" }));
    expect(command).toHaveBeenLastCalledWith("judge", { playerId: "ola", correct: true });
    fireEvent.click(screen.getByRole("button", { name: "+200" }));
    expect(command).toHaveBeenLastCalledWith("award", { playerId: "ola", award: "plus" });
  });

  it("zasady: wlasny czas zapisuje sie po wyjsciu z pola i miesci sie w granicach", () => {
    const onChange = vi.fn();
    render(<SettingsForm value={DEFAULTS} onChange={onChange} inGame />);
    const input = screen.getByLabelText("Własny czas w sekundach");
    fireEvent.change(input, { target: { value: "2" } });
    expect(onChange).not.toHaveBeenCalled();
    fireEvent.blur(input);
    expect(onChange).toHaveBeenCalledWith({ ...DEFAULTS, timerS: 5 });
    // druga zmiana przed odpowiedzia serwera nie cofa pierwszej
    fireEvent.click(screen.getByRole("button", { name: "Połowa" }));
    expect(onChange).toHaveBeenLastCalledWith({ ...DEFAULTS, timerS: 5, penaltyPct: 50 });
    expect(screen.queryByText("Też gra")).toBeNull();
  });
});
