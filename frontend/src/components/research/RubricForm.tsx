import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { nextRow, type Answers, type Row } from "@/components/research/rubric";
import { Button } from "@/components/ui/Button";
import { cn } from "@/lib/utils";

type Props = { rows: Row[]; busy: boolean; onSave: (answers: Answers) => void };

// rubryka oceny: cyfra wybiera odpowiedz i przechodzi dalej, strzalki zmieniaja wiersz, Enter zapisuje
export function RubricForm({ rows, busy, onSave }: Props) {
  const { t } = useTranslation("research");
  const [answers, setAnswers] = useState<Answers>({});
  const [active, setActive] = useState(0);
  const ready = nextRow(rows, answers) === rows.length;

  function pick(row: number, choice: number) {
    const next = { ...answers, [rows[row].id]: rows[row].choices[choice].value };
    setAnswers(next);
    // poprawka wczesniejszej oceny wraca do pierwszego pustego wiersza
    setActive(Math.min(nextRow(rows, next), rows.length - 1));
  }

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.ctrlKey || e.altKey || e.metaKey || e.repeat) return;
      const digit = Number(e.key);
      if (digit >= 1 && digit <= rows[active].choices.length) pick(active, digit - 1);
      else if (e.key === "ArrowUp") setActive((a) => Math.max(0, a - 1));
      else if (e.key === "ArrowDown") setActive((a) => Math.min(rows.length - 1, a + 1));
      else if (e.key === "Enter" && ready && !busy) onSave(answers);
      else return;
      e.preventDefault();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  return (
    <div className="flex flex-col gap-1">
      {rows.map((row, i) => (
        <div
          key={row.id}
          role="group"
          aria-label={t(`criteria.${row.id}`)}
          className={cn(
            "flex flex-col gap-1.5 border-l-4 py-2 pl-3",
            i === active ? "border-acc bg-surf2" : "border-transparent",
          )}
        >
          <span>
            {t(`criteria.${row.id}`)}{" "}
            <span className="text-sm text-mut">{t(`rate.help.${row.id}`)}</span>
          </span>
          <div className="flex flex-wrap gap-2">
            {row.choices.map((c, k) => (
              <button
                key={k}
                type="button"
                aria-pressed={answers[row.id] === c.value}
                onClick={() => pick(i, k)}
                className={cn(
                  "min-w-9 border px-2.5 py-1 text-sm",
                  answers[row.id] === c.value
                    ? "border-acc bg-acc font-bold text-accfg"
                    : "border-line bg-bg text-mut hover:text-fg",
                )}
              >
                {typeof c.value === "number" ? (
                  c.label
                ) : (
                  <>
                    <span className="font-pixel text-[12px]">{k + 1}</span>{" "}
                    {row.id === "bloom"
                      ? t(`generate:review.bloom.${c.label}`)
                      : t(`rate.${c.label}`)}
                  </>
                )}
              </button>
            ))}
          </div>
        </div>
      ))}
      <Button
        className="mt-3 self-start"
        disabled={!ready}
        busy={busy}
        onClick={() => onSave(answers)}
      >
        {t("rate.save")}
      </Button>
      <p className="text-sm text-mut">{t("rate.keys")}</p>
    </div>
  );
}
