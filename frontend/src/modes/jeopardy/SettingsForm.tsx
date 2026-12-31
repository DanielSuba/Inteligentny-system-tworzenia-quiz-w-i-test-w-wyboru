import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { JeopardySettings } from "@/api/jeopardy";
import { cn } from "@/lib/utils";

type Props = {
  value: JeopardySettings;
  onChange: (s: JeopardySettings) => void;
  inGame?: boolean; // w trakcie gry: bez udzialu hosta i limitu graczy
};

const chip = (on: boolean) =>
  cn(
    "min-h-10 border px-3 py-1 text-sm",
    on ? "border-acc text-acc" : "border-line text-mut hover:text-fg",
  );
const TIMES = [30, 60, 90, 120];

// zasady Jeopardy: te same pola przed gra i w panelu hosta
export function SettingsForm({ value, onChange, inGame = false }: Props) {
  const { t } = useTranslation("jeopardy");
  // w trakcie gry nowe zasady wracaja z serwera z opoznieniem: formularz pokazuje je od razu,
  // a druga szybka zmiana nie cofa pierwszej
  const [s, setDraft] = useState(value);
  const [seen, setSeen] = useState(value);
  if (JSON.stringify(seen) !== JSON.stringify(value)) {
    setSeen(value);
    setDraft(value);
  }
  const [time, setTime] = useState(String(s.timerS));
  const patch = (p: Partial<JeopardySettings>) => {
    setDraft({ ...s, ...p });
    onChange({ ...s, ...p });
  };

  // wlasny czas: zapis po wyjsciu z pola (5-600 s)
  function saveTime(raw: string) {
    const n = Math.min(600, Math.max(5, Math.round(Number(raw)) || 60));
    setTime(String(n));
    if (n !== s.timerS || !s.timerOn) patch({ timerS: n, timerOn: true });
  }

  const row = (label: string, body: ReactNode, hint?: string) => (
    <div className="flex flex-col gap-1.5" role="group" aria-label={label}>
      <span className="text-sm text-mut">{label}</span>
      <div className="flex flex-wrap items-center gap-2">{body}</div>
      {hint && <p className="text-sm text-mut">{hint}</p>}
    </div>
  );
  const pick = <K extends keyof JeopardySettings>(k: K, options: JeopardySettings[K][]) =>
    options.map((o) => (
      <button
        type="button"
        key={String(o)}
        aria-pressed={s[k] === o}
        onClick={() => patch({ [k]: o } as Partial<JeopardySettings>)}
        className={chip(s[k] === o)}
      >
        {t(`settings.${k}_${o}`)}
      </button>
    ));

  return (
    <div className="flex flex-col gap-5">
      {row(
        t("settings.autoScore"),
        pick("autoScore", [false, true]),
        t(`settings.autoScoreHint_${s.autoScore}`),
      )}
      {row(
        t("settings.answerMode"),
        pick("answerMode", ["pass", "optIn"]),
        t(`settings.answerModeHint_${s.answerMode}`),
      )}
      {row(t("settings.stealOrder"), pick("stealOrder", ["order", "fastest"]))}
      {row(t("settings.penaltyPct"), pick("penaltyPct", [100, 50, 0]))}
      {row(
        t("settings.timer"),
        <>
          <button
            type="button"
            aria-pressed={!s.timerOn}
            onClick={() => patch({ timerOn: false })}
            className={chip(!s.timerOn)}
          >
            {t("settings.timerOff")}
          </button>
          {TIMES.map((n) => (
            <button
              type="button"
              key={n}
              aria-pressed={s.timerOn && s.timerS === n}
              onClick={() => saveTime(String(n))}
              className={chip(s.timerOn && s.timerS === n)}
            >
              {n} s
            </button>
          ))}
          <label className="flex items-center gap-2 text-sm text-mut">
            <input
              type="number"
              inputMode="numeric"
              min={5}
              max={600}
              value={time}
              onChange={(e) => setTime(e.target.value)}
              onBlur={() => Number(time) !== s.timerS && saveTime(time)}
              aria-label={t("settings.timerCustom")}
              className="w-20 border border-line bg-surf2 px-2 py-2 font-pixel text-fg outline-none focus:border-acc"
            />
            s
          </label>
        </>,
        t("settings.timerHint"),
      )}
      {row(
        t("settings.display"),
        pick("display", ["shared_screen", "own_device"]),
        t(`settings.displayHint_${s.display}`),
      )}
      {!inGame && (
        <>
          {row(t("settings.hostPlays"), pick("hostPlays", [false, true]))}
          <label className="flex flex-col gap-1.5 text-sm">
            <span className="text-mut">{t("settings.maxPlayers", { n: s.maxPlayers })}</span>
            <input
              type="range"
              min={2}
              max={16}
              value={s.maxPlayers}
              onChange={(e) => patch({ maxPlayers: Number(e.target.value) })}
              className="accent-[var(--acc)]"
            />
          </label>
        </>
      )}
    </div>
  );
}
