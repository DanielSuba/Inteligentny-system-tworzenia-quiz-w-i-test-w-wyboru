import { useEffect, useState } from "react";

type Props = {
  endsAt: number | null;
  limitS: number;
  paused: boolean;
  remainingMs: number | null;
  serverNow: () => number;
};

// licznik pytania wedlug zegara serwera (z poprawka przesuniecia); pikselowy pasek skokowy
export function Timer({ endsAt, limitS, paused, remainingMs, serverNow }: Props) {
  const [now, setNow] = useState(() => serverNow());
  useEffect(() => {
    const id = setInterval(() => setNow(serverNow()), 200);
    return () => clearInterval(id);
  }, [serverNow]);

  const left = paused ? (remainingMs ?? 0) : Math.max(0, (endsAt ?? now) - now);
  const total = limitS * 1000;
  const cells = 20;
  const lit = Math.ceil((left / total) * cells);
  return (
    <div className="flex items-center gap-3" aria-label={`${Math.ceil(left / 1000)} s`}>
      <span className="w-12 font-pixel text-[24px] text-acc">{Math.ceil(left / 1000)}</span>
      <div className="flex h-3 flex-1 gap-0.5" aria-hidden>
        {Array.from({ length: cells }, (_, i) => (
          <i key={i} className={i < lit ? "flex-1 bg-acc" : "flex-1 bg-surf2"} />
        ))}
      </div>
    </div>
  );
}
