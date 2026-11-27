import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { GameView } from "@/api/games";
import { cmd } from "@/modes/kahoot/commands";
import { Leaderboard } from "@/modes/kahoot/Leaderboard";
import { Pilot } from "@/modes/kahoot/Pilot";
import { Timer } from "@/modes/kahoot/Timer";

type Q = NonNullable<GameView["question"]>;

const question = (type: Q["type"], texts: (string | null)[]): Q =>
  ({
    key: "q0",
    type,
    text: null,
    media: null,
    timeLimitS: 20,
    options: texts.map((text, i) => ({ key: `o${i}`, text })),
  }) as unknown as Q;

describe("pilot gracza", () => {
  it("pytanie jednokrotne: klik wysyla od razu", () => {
    const onAnswer = vi.fn();
    render(
      <Pilot
        q={question("single", [null, null, null, null])}
        answered={false}
        onAnswer={onAnswer}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "C" }));
    expect(onAnswer).toHaveBeenCalledWith({ questionKey: "q0", optionKeys: ["o2"], odp: "" });
  });

  it("pytanie wielokrotne: zaznaczenie i wyslanie", () => {
    const onAnswer = vi.fn();
    render(
      <Pilot q={question("multi", ["A1", "B1", "C1"])} answered={false} onAnswer={onAnswer} />,
    );
    const send = screen.getByRole("button", { name: "Wyślij" });
    expect(send).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "A1" }));
    fireEvent.click(screen.getByRole("button", { name: "C1" }));
    fireEvent.click(send);
    expect(onAnswer).toHaveBeenCalledWith({ questionKey: "q0", optionKeys: ["o0", "o2"], odp: "" });
  });

  it("pytanie otwarte i stan po odpowiedzi", () => {
    const onAnswer = vi.fn();
    const { rerender } = render(
      <Pilot q={question("open", [])} answered={false} onAnswer={onAnswer} />,
    );
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "Paryz" } });
    fireEvent.click(screen.getByRole("button", { name: "Wyślij" }));
    expect(onAnswer).toHaveBeenCalledWith({ questionKey: "q0", optionKeys: [], odp: "Paryz" });
    rerender(<Pilot q={question("open", [])} answered onAnswer={onAnswer} />);
    expect(screen.getByText("Odpowiedź wysłana")).toBeInTheDocument();
  });
});

describe("ranking i licznik", () => {
  it("ranking pokazuje przyrost tylko w trakcie gry", () => {
    const view = {
      leaderboard: [
        { id: "a", nickname: "Ola", score: 1800, delta: 900 },
        { id: "b", nickname: "Jan", score: 700, delta: 0 },
      ],
      me: null,
    } as unknown as GameView;
    const { rerender } = render(<Leaderboard view={view} />);
    expect(screen.getByText("Ranking")).toBeInTheDocument();
    expect(screen.getByText("+900")).toBeInTheDocument();
    rerender(<Leaderboard view={view} final />);
    expect(screen.getByText("Wyniki")).toBeInTheDocument();
    expect(screen.queryByText("+900")).not.toBeInTheDocument();
  });

  it("licznik liczy wedlug zegara serwera, w pauzie pokazuje zapamietany czas", () => {
    const now = () => 100_000;
    const { rerender } = render(
      <Timer endsAt={112_300} limitS={20} paused={false} remainingMs={null} serverNow={now} />,
    );
    expect(screen.getByText("13")).toBeInTheDocument();
    rerender(<Timer endsAt={null} limitS={20} paused remainingMs={4_000} serverNow={now} />);
    expect(screen.getByText("4")).toBeInTheDocument();
  });

  it("polecenie hosta ma wszystkie pola", () => {
    expect(cmd("addTime", { seconds: 10 })).toEqual({
      action: "addTime",
      seconds: 10,
      playerId: null,
      delta: null,
      correct: null,
    });
  });
});
