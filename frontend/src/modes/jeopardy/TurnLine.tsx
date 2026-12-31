import { useTranslation } from "react-i18next";
import type { JeopardyView } from "@/api/jeopardy";
import { cn } from "@/lib/utils";

// kto teraz wybiera pytanie
export function TurnLine({ view, big = false }: { view: JeopardyView; big?: boolean }) {
  const { t } = useTranslation("jeopardy");
  const p = view.players.find((x) => x.id === view.turnId);
  const mine = !!p && p.id === view.me?.id;
  return (
    <p
      role="status"
      className={cn(
        "font-pixel",
        big ? "text-[32px]" : "text-[16px]",
        mine ? "text-acc" : "text-mut",
      )}
    >
      {mine ? t("yourTurn") : p ? t("turnOf", { name: p.nickname }) : t("noPlayers")}
    </p>
  );
}
