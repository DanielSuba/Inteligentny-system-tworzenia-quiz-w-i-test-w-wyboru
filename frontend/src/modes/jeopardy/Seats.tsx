import { useTranslation } from "react-i18next";
import type { JeopardyView } from "@/api/jeopardy";
import { cn } from "@/lib/utils";

type Props = { view: JeopardyView; big?: boolean };

// gracze w kolejnosci wybierania: czyja kolej, wynik, kto juz odpowiedzial
export function Seats({ view, big = false }: Props) {
  const { t } = useTranslation("jeopardy");
  const asking = view.phase === "question";
  const activeId = view.mainId ?? view.turnId;
  return (
    <ol className={cn("grid gap-x-6", big ? "sm:grid-cols-2 lg:grid-cols-4" : "sm:grid-cols-2")}>
      {view.players.map((p) => (
        <li
          key={p.id}
          aria-current={p.id === activeId || undefined}
          className={cn(
            "flex items-center gap-2 border-b border-dashed border-line py-2",
            big && "text-xl",
            p.id === activeId && "text-acc",
          )}
        >
          <i
            className={cn("block size-2 shrink-0", p.connected ? "bg-ok" : "bg-line")}
            title={t(p.connected ? "online" : "offline")}
          />
          <span className={cn("min-w-0 flex-1 truncate", view.me?.id === p.id && "font-bold")}>
            {p.nickname}
          </span>
          {asking && p.move !== "none" && (
            <span className="text-xs text-mut">{t(`moves.${p.move}`)}</span>
          )}
          <span className={cn("font-pixel text-[16px]", p.score < 0 && "text-bad")}>{p.score}</span>
        </li>
      ))}
    </ol>
  );
}
