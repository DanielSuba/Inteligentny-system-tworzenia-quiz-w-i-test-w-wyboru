import { useTranslation } from "react-i18next";
import type { GameView } from "@/api/games";
import { cn } from "@/lib/utils";

type Props = { view: GameView; final?: boolean; limit?: number };

// ranking po pytaniu (z przyrostem punktow) albo wyniki koncowe
export function Leaderboard({ view, final = false, limit = 10 }: Props) {
  const { t } = useTranslation("game");
  const rows = view.leaderboard.slice(0, limit);
  return (
    <div className="flex flex-col gap-3">
      <h2 className="pixel uppercase text-acc">{final ? t("board.final") : t("board.title")}</h2>
      <ol className="flex flex-col">
        {rows.map((r, i) => (
          <li
            key={r.id}
            className={cn(
              "flex items-center gap-4 border-b border-dashed border-line py-2 text-lg",
              view.me?.id === r.id && "text-acc",
            )}
          >
            <span className="w-8 font-pixel text-[16px] text-mut">{i + 1}.</span>
            <span className="min-w-0 flex-1 truncate">{r.nickname}</span>
            {!final && r.delta > 0 && (
              <span className="font-pixel text-[12px] text-ok">+{r.delta}</span>
            )}
            <span className="font-pixel text-[16px]">{r.score}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}
