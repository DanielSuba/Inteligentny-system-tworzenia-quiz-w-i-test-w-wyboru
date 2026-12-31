import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import type { JeopardyView } from "@/api/jeopardy";
import { cn } from "@/lib/utils";

type Props = { view: JeopardyView; serverNow: () => number };

const CELLS = 20;

// licznik do ogladania: po czasie zmienia kolor, ale niczego nie zamyka
export function ClockView({ view, serverNow }: Props) {
  const { t } = useTranslation("jeopardy");
  const [now, setNow] = useState(() => serverNow());
  useEffect(() => {
    const id = setInterval(() => setNow(serverNow()), 250);
    return () => clearInterval(id);
  }, [serverNow]);

  if (!view.timerS) return null;
  const left = view.timerLeftMs ?? Math.max(0, (view.timerEndsAt ?? now) - now);
  const sec = Math.ceil(left / 1000);
  const lit = Math.ceil((left / (view.timerS * 1000)) * CELLS);
  const over = sec <= 0;
  return (
    <div className="flex items-center gap-3">
      <span className={cn("font-pixel text-[24px]", over ? "text-bad" : "text-acc")} role="timer">
        {over ? t("timeUp") : `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, "0")}`}
      </span>
      <span className="flex h-3 flex-1 gap-0.5" aria-hidden>
        {Array.from({ length: CELLS }, (_, i) => (
          <i key={i} className={cn("flex-1", i < lit ? "bg-acc" : over ? "bg-bad" : "bg-surf2")} />
        ))}
      </span>
      {view.timerLeftMs !== null && !over && (
        <span className="text-sm text-mut">{t("timerStopped")}</span>
      )}
    </div>
  );
}
