import type { CSSProperties } from "react";
import { useTranslation } from "react-i18next";
import type { JeopardyView } from "@/api/jeopardy";
import { cn } from "@/lib/utils";

type Props = {
  view: JeopardyView;
  onPick?: (key: string) => void; // brak = plansza tylko do ogladania
  big?: boolean; // telewizor
};

// plansza: na telefonie kategoria to rzad pol, na szerszym ekranie kolumna
export function Board({ view, onPick, big = false }: Props) {
  const { t } = useTranslation("jeopardy");
  // telewizor: cala plansza i lista graczy maja sie zmiescic bez przewijania
  const longest = Math.max(1, ...view.categories.map((c) => c.tiles.length));
  // telefon: przy wielu pytaniach po 5 pol w rzedzie; jedna kategoria tak samo na kazdym ekranie
  const cols = longest > 6 ? 5 : longest;
  const single = view.categories.length === 1;
  const rows = single ? Math.ceil(longest / cols) : longest;
  const many = rows > 6; // nizsze pola i mniejsze odstepy
  const other = 24 + 3 * Math.ceil(view.players.length / 4); // naglowki i gracze w rem
  const tile = `clamp(${many ? 1.75 : 2.25}rem, calc((100vh - ${other}rem) / ${rows}), 6rem)`;
  return (
    <div
      style={{ "--n": view.categories.length, "--cols": cols, "--tile": tile } as CSSProperties}
      className="grid gap-4 sm:grid-cols-[repeat(var(--n),minmax(0,1fr))] sm:gap-3"
    >
      {view.categories.map((c, i) => (
        <section key={i} aria-label={c.name} className="flex min-w-0 flex-col gap-2 sm:gap-3">
          <h3
            className={cn(
              "font-bold break-words sm:flex sm:min-h-14 sm:items-end sm:justify-center sm:text-center",
              big ? "sm:text-xl" : "sm:text-sm",
            )}
          >
            {c.name}
          </h3>
          <div
            className={cn(
              "grid grid-cols-[repeat(var(--cols),minmax(0,1fr))] gap-2",
              !single && "sm:grid-cols-1",
              many ? "sm:gap-1.5" : "sm:gap-3",
            )}
          >
            {c.tiles.map((q) => (
              <button
                key={q.key}
                type="button"
                disabled={q.done || !onPick}
                onClick={() => onPick?.(q.key)}
                aria-label={t(q.done ? "tileDone" : "tile", { name: c.name, value: q.value })}
                className={cn(
                  "min-w-0 border font-pixel text-[16px] shadow-ring",
                  big
                    ? "h-(--tile) text-[24px] leading-none"
                    : many
                      ? "h-12 sm:h-10"
                      : "h-12 sm:h-14",
                  q.done ? "border-line bg-transparent opacity-30" : "bg-surf2 text-acc",
                  !q.done &&
                    (onPick ? "border-acc active:bg-acc active:text-accfg" : "border-line"),
                )}
              >
                {q.done ? "" : q.value}
              </button>
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}
