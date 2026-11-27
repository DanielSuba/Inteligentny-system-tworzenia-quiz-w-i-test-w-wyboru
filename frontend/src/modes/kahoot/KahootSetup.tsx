import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import { createGame, type GameSettings } from "@/api/games";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";
import { cn } from "@/lib/utils";

type Props = { quizId: string; token: string | null };

const DEFAULTS: GameSettings = {
  display: "shared_screen",
  timeLimitS: 20,
  basePoints: 1000,
  speedBonus: true,
  streakBonus: true,
  openGrading: "auto",
  maxPlayers: 16,
  shuffleQuestions: false,
  shuffleOptions: false,
  leaderboardEach: true,
  hostPlays: false,
  pauseOnHostLeave: true,
};

const chip = (on: boolean) =>
  cn("border px-3 py-1 text-sm", on ? "border-acc text-acc" : "border-line text-mut hover:text-fg");

// ustawienia gry Kahoot przed utworzeniem pokoju
export function KahootSetup({ quizId, token }: Props) {
  const { t } = useTranslation("game");
  const navigate = useNavigate();
  const [s, setS] = useState<GameSettings>(DEFAULTS);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const patch = (p: Partial<GameSettings>) => setS((x) => ({ ...x, ...p }));

  async function create() {
    setBusy(true);
    setError("");
    try {
      const res = await createGame({ quizId, settings: s, token });
      navigate(`/host/${res.code}`);
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
    }
  }

  const toggle = (k: keyof GameSettings, label: string) => (
    <label key={k} className="flex items-center gap-2 text-sm">
      <input
        type="checkbox"
        checked={s[k] as boolean}
        onChange={(e) => patch({ [k]: e.target.checked } as Partial<GameSettings>)}
        className="size-4 accent-[var(--acc)]"
      />
      {label}
    </label>
  );
  const row = (label: string, body: ReactNode) => (
    <div className="flex flex-col gap-1.5">
      <span className="text-sm text-mut">{label}</span>
      <div className="flex flex-wrap gap-2">{body}</div>
    </div>
  );

  return (
    <div className="flex flex-col gap-5">
      {row(
        t("setup.display"),
        (["shared_screen", "own_device"] as const).map((d) => (
          <button
            key={d}
            aria-pressed={s.display === d}
            onClick={() => patch({ display: d })}
            className={chip(s.display === d)}
          >
            {t(`setup.${d}`)}
          </button>
        )),
      )}
      <p className="-mt-3 text-sm text-mut">{t(`setup.${s.display}Hint`)}</p>
      {row(
        t("setup.time"),
        [10, 20, 30, 60].map((n) => (
          <button
            key={n}
            aria-pressed={s.timeLimitS === n}
            onClick={() => patch({ timeLimitS: n })}
            className={chip(s.timeLimitS === n)}
          >
            {n} s
          </button>
        )),
      )}
      {row(
        t("setup.open"),
        (["auto", "host"] as const).map((g) => (
          <button
            key={g}
            aria-pressed={s.openGrading === g}
            onClick={() => patch({ openGrading: g })}
            className={chip(s.openGrading === g)}
          >
            {t(`setup.grading_${g}`)}
          </button>
        )),
      )}
      <label className="flex flex-col gap-1.5 text-sm">
        <span className="text-mut">{t("setup.maxPlayers", { n: s.maxPlayers })}</span>
        <input
          type="range"
          min={2}
          max={16}
          value={s.maxPlayers}
          onChange={(e) => patch({ maxPlayers: Number(e.target.value) })}
          className="accent-[var(--acc)]"
        />
      </label>
      <div className="grid gap-2 sm:grid-cols-2">
        {toggle("speedBonus", t("setup.speedBonus"))}
        {toggle("streakBonus", t("setup.streakBonus"))}
        {toggle("shuffleQuestions", t("setup.shuffleQuestions"))}
        {toggle("shuffleOptions", t("setup.shuffleOptions"))}
        {toggle("leaderboardEach", t("setup.leaderboardEach"))}
        {toggle("hostPlays", t("setup.hostPlays"))}
        {toggle("pauseOnHostLeave", t("setup.pauseOnHostLeave"))}
      </div>
      {error && <Notice kind="error">{error}</Notice>}
      <Button className="self-start" onClick={create} busy={busy}>
        {t("setup.create")}
      </Button>
    </div>
  );
}
