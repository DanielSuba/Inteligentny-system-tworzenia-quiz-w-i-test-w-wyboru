import { useState, type CSSProperties, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import type { AnswerEvent, GameView } from "@/api/games";
import { answerColor, letters, shapes } from "@/components/quiz/answerLook";
import { MatchAnswer } from "@/components/quiz/MatchAnswer";
import { Button } from "@/components/ui/Button";
import { PixelIcon } from "@/components/ui/PixelIcon";
import { cn } from "@/lib/utils";

type Props = {
  q: NonNullable<GameView["question"]>;
  answered: boolean;
  textList?: boolean; // odpowiedzi z dluzszym tekstem: na telefonie jedna pod druga
  onAnswer: (a: AnswerEvent) => void;
};

// pilot gracza: kolorowe ksztalty (wspolny ekran: bez tresci), pole tekstowe dla pytania otwartego
export function Pilot({ q, answered, textList, onAnswer }: Props) {
  const { t } = useTranslation("game");
  const [picked, setPicked] = useState<string[]>([]);
  const [odp, setOdp] = useState("");
  const many = q.options.length > 4;

  if (answered) return <p className="font-pixel text-[24px] text-acc">{t("play.sent")}</p>;

  // dopasowanie: elementy i wiadra z tekstem (takze na wspolnym ekranie)
  if (q.type === "match")
    return (
      <MatchAnswer
        items={q.options.map((o) => ({ id: o.key, text: o.text }))}
        buckets={q.buckets}
        sendLabel={t("play.send")}
        onSend={(matches) => onAnswer({ questionKey: q.key, optionKeys: [], odp: "", matches })}
      />
    );

  if (q.type === "open") {
    const send = (e: FormEvent) => {
      e.preventDefault();
      if (odp.trim()) onAnswer({ questionKey: q.key, optionKeys: [], odp });
    };
    return (
      <form onSubmit={send} className="flex flex-col gap-3 sm:flex-row">
        <input
          value={odp}
          onChange={(e) => setOdp(e.target.value)}
          autoFocus
          maxLength={500}
          placeholder={t("play.typeAnswer")}
          aria-label={t("play.typeAnswer")}
          className="min-w-0 flex-1 border border-line bg-surf2 px-3 py-3 text-lg shadow-ring outline-none focus:border-acc"
        />
        <Button type="submit">{t("play.send")}</Button>
      </form>
    );
  }

  function pick(key: string) {
    if (q.type === "multi")
      setPicked((p) => (p.includes(key) ? p.filter((x) => x !== key) : [...p, key]));
    else onAnswer({ questionKey: q.key, optionKeys: [key], odp: "" });
  }

  return (
    <div className="flex flex-col gap-3">
      {q.type === "multi" && <p className="text-sm text-mut">{t("play.multiHint")}</p>}
      <div
        className={cn(
          "grid gap-3",
          textList ? "sm:grid-cols-2" : many ? "grid-cols-2 sm:grid-cols-3" : "grid-cols-2",
        )}
      >
        {q.options.map((o, i) => (
          <button
            key={o.key}
            onClick={() => pick(o.key)}
            aria-pressed={picked.includes(o.key)}
            aria-label={o.text ?? `${letters[i]}`}
            className={cn(
              "flex items-center gap-3 border-2 px-4 py-3 text-left text-lg font-bold shadow-ring",
              textList ? "min-h-14" : "min-h-20",
              picked.includes(o.key) ? "border-fg" : "border-transparent",
            )}
            style={{ background: answerColor(i), color: "#111" } as CSSProperties}
          >
            <PixelIcon name={shapes[i]} scale={3} />
            <span className="min-w-0 flex-1 break-words">{o.text ?? ""}</span>
            <span className="font-pixel text-[16px]">{letters[i]}</span>
          </button>
        ))}
      </div>
      {q.type === "multi" && (
        <Button
          className="self-start"
          disabled={!picked.length}
          onClick={() => onAnswer({ questionKey: q.key, optionKeys: picked, odp: "" })}
        >
          {t("play.send")}
        </Button>
      )}
    </div>
  );
}
