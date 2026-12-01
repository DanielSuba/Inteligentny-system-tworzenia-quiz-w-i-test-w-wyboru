import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { changeType, emptyDraft, toPayload, validate } from "@/components/quiz/draft";
import { MatchAnswer } from "@/components/quiz/MatchAnswer";
import { matchText } from "@/components/quiz/matchText";

const labels = { yes: "Prawda", no: "Fałsz" };
const items = [
  { id: "r", text: "Róża" },
  { id: "c", text: "Chaber" },
  { id: "k", text: "Kamień" },
];
const buckets = ["Czerwony", "Niebieski"];

describe("dopasowanie", () => {
  it("stuknij element, potem wiadro; wysyla przypisania", () => {
    const onSend = vi.fn();
    render(<MatchAnswer items={items} buckets={buckets} onSend={onSend} />);
    const send = screen.getByRole("button", { name: "Sprawdź" });
    expect(send).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Róża" }));
    fireEvent.click(screen.getByRole("group", { name: "Czerwony" }));
    fireEvent.click(screen.getByRole("button", { name: "Chaber" }));
    fireEvent.click(screen.getByRole("group", { name: "Niebieski" }));
    fireEvent.click(send);
    expect(onSend).toHaveBeenCalledWith({ r: 0, c: 1 });
  });

  it("po sprawdzeniu pokazuje, gdzie powinien byc zly element", () => {
    render(
      <MatchAnswer items={items} buckets={buckets} correct={{ r: 0, c: 1 }} onSend={vi.fn()} />,
    );
    // nic nie ulozone: elementy z wiader sa bledne, pulapka z boku dobrze
    expect(screen.getByText("powinno być: Czerwony")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Sprawdź" })).not.toBeInTheDocument();
    expect(matchText(items, buckets, { r: 0, c: 1 })).toBe("Róża → Czerwony, Chaber → Niebieski");
  });

  it("szkic: zmiana typu, walidacja i dane do zapisu", () => {
    let d = changeType(emptyDraft("single", labels), "match", labels);
    expect(d.buckets).toEqual(["", ""]);
    d = {
      ...d,
      text: "Kwiaty",
      buckets: ["Czerwony", "Niebieski"],
      options: [
        { text: "Róża", isCorrect: false, bucket: 0 },
        { text: "Kamień", isCorrect: false, bucket: null },
      ],
    };
    expect(validate(d)).toBeNull();
    expect(validate({ ...d, maxErrors: 2 })).toBe("errors.maxErrors");
    expect(validate({ ...d, buckets: ["A", "a"] })).toBe("errors.bucketsDuplicate");
    const p = toPayload(d);
    expect(p.buckets).toEqual(["Czerwony", "Niebieski"]);
    expect(p.options?.map((o) => o.bucket)).toEqual([0, null]);
    // powrot do pytania wyboru: bez wiader
    expect(toPayload(changeType(d, "single", labels)).buckets).toEqual([]);
  });
});
