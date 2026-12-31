import { useTranslation } from "react-i18next";
import type { BoardCategory, BoardQuestion } from "@/api/jeopardy";
import { Button } from "@/components/ui/Button";
import { PixelIcon } from "@/components/ui/PixelIcon";
import { cn } from "@/lib/utils";
import {
  MAX_CATS,
  MAX_TILES,
  moveTile,
  setValue,
  shiftTile,
  unused,
} from "@/modes/jeopardy/layout";

type Props = {
  cats: BoardCategory[];
  questions: BoardQuestion[];
  showErrors: boolean;
  onChange: (cats: BoardCategory[]) => void;
};

const box = "border bg-surf2 px-2 py-2 text-fg outline-none focus:border-acc";
const iconBtn = "flex size-10 shrink-0 items-center justify-center text-mut hover:text-fg";

// ukladanie planszy: nazwy kategorii, wartosci, kolejnosc i przenoszenie pytan
export function BoardEditor({ cats, questions, showErrors, onChange }: Props) {
  const { t } = useTranslation("jeopardy");
  const byId = new Map(questions.map((q) => [q.id, q]));
  const rest = unused(cats, questions);

  // lista "przenies do": kategorie z wolnym miejscem i "poza plansze"
  const moveSelect = (questionId: string, from: number | null) => (
    <select
      value={from ?? ""}
      aria-label={t("editor.moveTo")}
      onChange={(e) =>
        onChange(moveTile(cats, questionId, e.target.value === "" ? null : Number(e.target.value)))
      }
      className={cn(box, "w-36 max-w-full border-line text-sm")}
    >
      <option value="">{t("editor.off")}</option>
      {cats.map((c, i) => (
        <option key={i} value={i} disabled={i !== from && c.tiles.length >= MAX_TILES}>
          {c.name || t("editor.unnamed", { n: i + 1 })}
        </option>
      ))}
    </select>
  );

  return (
    <div className="flex flex-col gap-6">
      {cats.map((c, ci) => (
        <section key={ci} className="flex flex-col gap-1">
          <div className="flex items-center gap-2">
            <input
              value={c.name}
              maxLength={50}
              aria-label={t("editor.name", { n: ci + 1 })}
              placeholder={t("editor.name", { n: ci + 1 })}
              onChange={(e) =>
                onChange(cats.map((x, i) => (i === ci ? { ...x, name: e.target.value } : x)))
              }
              className={cn(
                box,
                "min-w-0 flex-1 font-bold",
                showErrors && !c.name.trim() ? "border-bad" : "border-line",
              )}
            />
            <button
              type="button"
              onClick={() => onChange(cats.filter((_, i) => i !== ci))}
              aria-label={t("editor.removeCategory", { name: c.name })}
              className={cn(iconBtn, "hover:text-bad")}
            >
              <PixelIcon name="trash" scale={1} />
            </button>
          </div>
          {!c.tiles.length && (
            <p className={cn("py-2 text-sm", showErrors ? "text-bad" : "text-mut")}>
              {t("editor.empty")}
            </p>
          )}
          <ul className="flex flex-col">
            {c.tiles.map((tile, i) => (
              <li
                key={tile.questionId}
                className="flex flex-wrap items-center gap-2 border-b border-dashed border-line py-2"
              >
                <input
                  type="number"
                  inputMode="numeric"
                  min={10}
                  max={10000}
                  step={50}
                  value={tile.value || ""}
                  aria-label={t("editor.value")}
                  onChange={(e) => onChange(setValue(cats, ci, i, Number(e.target.value)))}
                  className={cn(
                    box,
                    "w-20 font-pixel",
                    tile.value >= 10 && tile.value <= 10000 ? "border-line" : "border-bad",
                  )}
                />
                <span className="line-clamp-2 min-w-0 flex-1 basis-40 text-sm">
                  {byId.get(tile.questionId)?.text}
                </span>
                <span className="flex items-center">
                  <button
                    type="button"
                    disabled={i === 0}
                    onClick={() => onChange(shiftTile(cats, ci, i, -1))}
                    aria-label={t("editor.up")}
                    className={cn(iconBtn, "disabled:opacity-30")}
                  >
                    <PixelIcon name="up" scale={1} />
                  </button>
                  <button
                    type="button"
                    disabled={i === c.tiles.length - 1}
                    onClick={() => onChange(shiftTile(cats, ci, i, 1))}
                    aria-label={t("editor.down")}
                    className={cn(iconBtn, "disabled:opacity-30")}
                  >
                    <PixelIcon name="down" scale={1} />
                  </button>
                  {moveSelect(tile.questionId, ci)}
                </span>
              </li>
            ))}
          </ul>
        </section>
      ))}
      {cats.length < MAX_CATS && (
        <Button
          variant="secondary"
          className="self-start"
          onClick={() => onChange([...cats, { name: "", tiles: [] }])}
        >
          {t("editor.addCategory")}
        </Button>
      )}
      {rest.length > 0 && (
        <details>
          <summary className="cursor-pointer py-2 text-sm text-mut hover:text-fg">
            {t("editor.unused", { n: rest.length })}
          </summary>
          <ul className="flex flex-col">
            {rest.map((q) => (
              <li
                key={q.id}
                className="flex flex-wrap items-center gap-2 border-b border-dashed border-line py-2"
              >
                <span className="line-clamp-2 min-w-0 flex-1 basis-40 text-sm text-mut">
                  {q.text}
                </span>
                {moveSelect(q.id, null)}
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}
