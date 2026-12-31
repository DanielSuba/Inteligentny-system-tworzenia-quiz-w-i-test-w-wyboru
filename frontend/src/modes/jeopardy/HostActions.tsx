import { useTranslation } from "react-i18next";
import type { JeopardyView } from "@/api/jeopardy";
import { Button } from "@/components/ui/Button";
import type { Command } from "@/modes/jeopardy/commands";

type Props = { view: JeopardyView; command: Command };

// glowny krok hosta w danej fazie; na telefonie przyklejony do dolu ekranu
export function HostActions({ view, command }: Props) {
  const { t } = useTranslation("jeopardy");
  const step = {
    lobby: ["start", "host.start"],
    question: ["close", "host.close"],
    judging: ["confirm", "host.confirm"],
    reveal: ["next", view.tilesLeft ? "host.next" : "host.finish"],
  } as const;
  if (view.phase === "board" || view.phase === "finished") return null;
  const [action, label] = step[view.phase];
  // odpowiadanie jeszcze trwa: przycisk mniej widoczny, zeby go nie nacisnac za wczesnie
  const early = view.phase === "question" && !view.host?.ready;
  return (
    <div className="sticky bottom-0 z-10 -mx-4 border-t border-line bg-bg px-4 py-3 lg:static lg:mx-0 lg:px-0">
      <Button
        variant={early ? "secondary" : "primary"}
        className="min-h-12 w-full lg:w-auto"
        onClick={() => command(action)}
      >
        {t(label)}
      </Button>
    </div>
  );
}

// rzadsze polecenia: licznik, pominiecie gracza, zwrot i anulowanie pytania, poprawka oceny
export function HostExtras({ view, command }: Props) {
  const { t } = useTranslation("jeopardy");
  const { phase } = view;
  const turn = view.players.find((p) => p.id === view.turnId);
  const main = view.players.find((p) => p.id === view.mainId);
  const btn = (action: Parameters<Command>[0], label: string) => (
    <Button
      key={label}
      variant="secondary"
      className="min-h-11 px-3 text-sm"
      onClick={() => command(action)}
    >
      {label}
    </Button>
  );
  const asked = phase === "question";
  const list = [
    phase === "board" && turn && btn("skipPlayer", t("host.skipTurn", { name: turn.nickname })),
    asked &&
      main &&
      main.move !== "skipped" &&
      btn("skipPlayer", t("host.skipMain", { name: main.nickname })),
    asked && view.timerEndsAt !== null && btn("timerStop", t("host.timerStop")),
    asked && view.timerLeftMs !== null && btn("timerStart", t("host.timerStart")),
    asked && btn("timerRestart", t(view.timerS ? "host.timerRestart" : "host.timerOn")),
    (asked || phase === "judging") && btn("returnTile", t("host.returnTile")),
    (asked || phase === "judging") && btn("cancel", t("host.cancel")),
    phase === "reveal" && !view.cancelled && btn("reopen", t("host.reopen")),
  ].filter(Boolean);
  return list.length ? <div className="flex flex-wrap gap-2">{list}</div> : null;
}
