import { useTranslation } from "react-i18next";
import type { JeopardyView } from "@/api/jeopardy";
import { cn } from "@/lib/utils";
import { signed } from "@/modes/jeopardy/commands";

// wynik pytania: kto co odpowiedzial i ile punktow dostal
export function Results({ view }: { view: JeopardyView }) {
  const { t } = useTranslation("jeopardy");
  if (view.cancelled) return <p className="font-pixel text-[16px] text-mut">{t("cancelled")}</p>;
  if (!view.results.length) return <p className="text-mut">{t("noAnswers")}</p>;
  return (
    <ul className="flex flex-col">
      {view.results.map((r) => (
        <li
          key={r.playerId}
          className="flex items-baseline gap-3 border-b border-dashed border-line py-2"
        >
          <span
            className={cn("min-w-0 flex-1 break-words", view.me?.id === r.playerId && "font-bold")}
          >
            {r.nickname}
            <span className="block text-sm text-mut">{r.odp || t("noAnswer")}</span>
          </span>
          <span
            className={cn(
              "font-pixel text-[16px]",
              r.points > 0 ? "text-ok" : r.points < 0 ? "text-bad" : "text-mut",
            )}
          >
            {signed(r.points)}
          </span>
        </li>
      ))}
    </ul>
  );
}

// koniec gry: ranking wedlug punktow
export function FinalRanking({ view, big = false }: { view: JeopardyView; big?: boolean }) {
  const { t } = useTranslation("game");
  const rows = [...view.players].sort((a, b) => a.rank - b.rank);
  return (
    <div className="flex flex-col gap-3">
      <h2 className="pixel uppercase text-acc">{t("board.final")}</h2>
      <ol className="flex flex-col">
        {rows.map((p) => (
          <li
            key={p.id}
            className={cn(
              "flex items-center gap-4 border-b border-dashed border-line py-2",
              big ? "text-2xl" : "text-lg",
              view.me?.id === p.id && "text-acc",
            )}
          >
            <span className="w-8 font-pixel text-[16px] text-mut">{p.rank}.</span>
            <span className="min-w-0 flex-1 truncate">{p.nickname}</span>
            <span className={cn("font-pixel text-[16px]", p.score < 0 && "text-bad")}>
              {p.score}
            </span>
          </li>
        ))}
      </ol>
    </div>
  );
}
