import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { JeopardyView } from "@/api/jeopardy";
import { Button } from "@/components/ui/Button";
import { cn } from "@/lib/utils";
import type { Command } from "@/modes/jeopardy/commands";

type Props = { view: JeopardyView; command: Command };

const sq =
  "flex size-11 shrink-0 items-center justify-center border border-line bg-surf2 font-pixel text-[16px] hover:border-acc";

// gracze u hosta: punkty + / −, a po stuknieciu nicku kolejnosc, kolej i wyrzucenie
export function HostSeats({ view, command }: Props) {
  const { t } = useTranslation("jeopardy");
  const [step, setStep] = useState(100);
  const [open, setOpen] = useState<string | null>(null);
  const ids = view.players.map((p) => p.id);
  // kto co zrobil ma sens tylko, gdy trwa odpowiadanie
  const moved = (p: { move: string }) => view.phase === "question" && p.move !== "none";
  const activeId = view.mainId ?? view.turnId;

  function shift(i: number, dir: -1 | 1) {
    const next = [...ids];
    [next[i], next[i + dir]] = [next[i + dir], next[i]];
    void command("order", { playerIds: next });
  }

  const amount = Math.min(100000, Math.max(1, step || 100));
  return (
    <section className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="pixel mr-auto uppercase">{t("host.players", { n: ids.length })}</h3>
        {view.phase !== "lobby" && (
          <label className="flex items-center gap-2 text-sm text-mut">
            {t("host.step")}
            <input
              type="number"
              inputMode="numeric"
              min={1}
              value={step || ""}
              onChange={(e) => setStep(Math.round(Number(e.target.value)))}
              className="w-20 border border-line bg-surf2 px-2 py-2 font-pixel text-fg outline-none focus:border-acc"
            />
          </label>
        )}
      </div>
      <ol className="flex flex-col">
        {view.players.map((p, i) => (
          <li key={p.id} className="flex flex-col gap-2 border-b border-dashed border-line py-2">
            <div className="flex items-center gap-2">
              <button
                type="button"
                aria-expanded={open === p.id}
                onClick={() => setOpen(open === p.id ? null : p.id)}
                className={cn(
                  "flex min-h-11 min-w-0 flex-1 items-center gap-2 text-left",
                  p.id === activeId && "text-acc",
                )}
              >
                <i
                  className={cn("block size-2 shrink-0", p.connected ? "bg-ok" : "bg-line")}
                  title={t(p.connected ? "online" : "offline")}
                />
                <span className="min-w-0">
                  <span className="block truncate">{p.nickname}</span>
                  {(moved(p) || !p.connected) && (
                    <span className="block text-xs text-mut">
                      {moved(p) ? t(`moves.${p.move}`) : t("offline")}
                    </span>
                  )}
                </span>
              </button>
              <span className={cn("font-pixel text-[16px]", p.score < 0 && "text-bad")}>
                {p.score}
              </span>
              {view.phase !== "lobby" && (
                <>
                  <button
                    type="button"
                    onClick={() => command("adjust", { playerId: p.id, delta: -amount })}
                    aria-label={t("host.minus", { n: amount, name: p.nickname })}
                    className={sq}
                  >
                    −
                  </button>
                  <button
                    type="button"
                    onClick={() => command("adjust", { playerId: p.id, delta: amount })}
                    aria-label={t("host.plus", { n: amount, name: p.nickname })}
                    className={sq}
                  >
                    +
                  </button>
                </>
              )}
            </div>
            {open === p.id && (
              <div className="flex flex-wrap gap-2">
                {view.phase === "board" && p.id !== view.turnId && (
                  <Button
                    variant="secondary"
                    className="min-h-11 px-3 text-sm"
                    onClick={() => command("setTurn", { playerId: p.id })}
                  >
                    {t("host.setTurn")}
                  </Button>
                )}
                <Button
                  variant="secondary"
                  className="min-h-11 px-3 text-sm"
                  disabled={i === 0}
                  onClick={() => shift(i, -1)}
                >
                  {t("host.earlier")}
                </Button>
                <Button
                  variant="secondary"
                  className="min-h-11 px-3 text-sm"
                  disabled={i === ids.length - 1}
                  onClick={() => shift(i, 1)}
                >
                  {t("host.later")}
                </Button>
                {!p.isHost && (
                  <Button
                    variant="ghost"
                    className="min-h-11 px-3 text-sm hover:text-bad"
                    onClick={() =>
                      window.confirm(t("host.kickConfirm", { name: p.nickname })) &&
                      command("kick", { playerId: p.id })
                    }
                  >
                    {t("host.kick")}
                  </Button>
                )}
              </div>
            )}
          </li>
        ))}
      </ol>
      {ids.length > 1 && view.phase === "lobby" && (
        <Button
          variant="secondary"
          className="self-start text-sm"
          onClick={() => command("shuffleOrder")}
        >
          {t("host.shuffle")}
        </Button>
      )}
    </section>
  );
}
