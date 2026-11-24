import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { TestResultView } from "@/modes/test/TestResultView";
import { TestStart } from "@/modes/test/TestStart";

const info = { title: "Chemia", questionCount: 5, open: true };

describe("test z linku", () => {
  it("start wymaga nicku i zgody", () => {
    const onStart = vi.fn();
    render(<TestStart info={info} busy={false} onStart={onStart} />);
    expect(screen.getByText("5 pytań")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Rozpocznij" }));
    expect(onStart).not.toHaveBeenCalled();
    expect(screen.getByText("Nick musi mieć od 2 do 24 znaków.")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Nick"), { target: { value: " Ola " } });
    fireEvent.click(screen.getByRole("button", { name: "Rozpocznij" }));
    expect(onStart).not.toHaveBeenCalled(); // brak zgody
    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: "Rozpocznij" }));
    expect(onStart).toHaveBeenCalledWith("Ola");
  });

  it("wynik bez odpowiedzi, gdy autor ich nie pokazuje", () => {
    render(<TestResultView r={{ score: 3, maxScore: 5, pct: 60, review: null }} nickname="Ola" />);
    expect(screen.getByText("3 / 5 · 60%")).toBeInTheDocument();
    expect(screen.getByText("Autor testu nie pokazuje poprawnych odpowiedzi.")).toBeInTheDocument();
  });

  it("wynik z lista odpowiedzi, gdy autor je pokazuje", () => {
    const review = [
      { text: "Symbol Fe?", correct: false, correctAnswers: ["Żelazo"], yourAnswer: ["Fluor"] },
    ];
    render(<TestResultView r={{ score: 0, maxScore: 1, pct: 0, review }} nickname="Ola" />);
    expect(screen.getByText("Twoja odpowiedź: Fluor")).toBeInTheDocument();
    expect(screen.getByText("Poprawna: Żelazo")).toBeInTheDocument();
  });
});
