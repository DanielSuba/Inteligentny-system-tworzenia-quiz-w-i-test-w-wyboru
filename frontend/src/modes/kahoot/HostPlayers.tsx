import { useTranslation } from "react-i18next";
import type { GameView, HostEvent } from "@/api/games";
import { PixelIcon } from "@/components/ui/PixelIcon";
import { cmd } from "@/modes/kahoot/commands";

type Props = { view: GameView; command: (h: HostEvent) => Promise<unknown> };

// gracze w panelu hosta: polaczenie, odpowiedz w biezacym pytaniu, korekta punktow, wyrzucenie
export function HostPlayers({ view, command }: Props) {
  const { t } = useTranslation("game");
  const players = view.players.filter((p) => !p.isHost || view.me?.id === p.id);
  return (
    <div className="flex flex-col gap-2">
      <span className="pixel uppercase text-mut">{t("lobby.players", { n: players.length })}</span>
      <ul className="flex flex-col">
        {players.map((p) => (
          <li
            key={p.id}
            className="flex items-center gap-2 border-b border-dashed border-line py-1.5 text-sm"
          >
            <i
              className={`block size-2 ${p.connected ? "bg-ok" : "bg-line"}`}
              title={p.connected ? t("host.online") : t("host.offline")}
            />
            <span className="min-w-0 flex-1 truncate">{p.nickname}</span>
            {view.phase === "question" && p.answered && (
              <span className="text-ok">
                <PixelIcon name="check" scale={1} />
              </span>
            )}
            <span className="w-14 text-right font-pixel">{p.score}</span>
            <button
              onClick={() => command(cmd("adjust", { playerId: p.id, delta: -100 }))}
              aria-label={t("host.minus", { name: p.nickname })}
              className="px-1 text-mut hover:text-fg"
            >
              −
            </button>
            <button
              onClick={() => command(cmd("adjust", { playerId: p.id, delta: 100 }))}
              aria-label={t("host.plus", { name: p.nickname })}
              className="px-1 text-mut hover:text-fg"
            >
              +
            </button>
            {!p.isHost && (
              <button
                onClick={() =>
                  window.confirm(t("host.kickConfirm", { name: p.nickname })) &&
                  command(cmd("kick", { playerId: p.id }))
                }
                aria-label={t("host.kick", { name: p.nickname })}
                className="text-mut hover:text-bad"
              >
                <PixelIcon name="close" scale={1} />
              </button>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
