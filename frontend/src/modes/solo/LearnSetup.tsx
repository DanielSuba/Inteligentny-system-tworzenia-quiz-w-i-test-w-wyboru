import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import {
  getLearnSetup,
  learnProgress,
  saveLearnSetup,
  type LearnSetup as Setup,
  type LearnStats,
} from "@/api/learn";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";
import { BoxBar } from "@/modes/solo/BoxBar";
import { boxColor, masteredFrom } from "@/modes/solo/boxColor";

type Props = { quizId: string; token: string | null };

// ustawienia nauki przed startem: liczba pudelek, szansa powrotu, podglad czestotliwosci
export function LearnSetup({ quizId, token }: Props) {
  const { t } = useTranslation("play");
  const navigate = useNavigate();
  const [setup, setSetup] = useState<Setup | null>(null);
  const [stats, setStats] = useState<LearnStats | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([getLearnSetup(quizId, token), learnProgress(quizId, token)])
      .then(([s, p]) => {
        setSetup(s);
        setStats(p);
      })
      .catch((e) => setError(errorText(e)));
  }, [quizId, token]);

  async function start() {
    if (!setup) return;
    setBusy(true);
    try {
      await saveLearnSetup(quizId, setup, token);
      navigate(`/learn/${quizId}${token ? `?token=${encodeURIComponent(token)}` : ""}`);
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
    }
  }

  if (error && !setup) return <Notice kind="error">{error}</Notice>;
  if (!setup || !stats) return <p className="pixel text-mut">{t("common:loading")}</p>;

  const pct = Math.round(setup.chance * 100);
  // pytania w pudelkach wyzszych niz nowa liczba (trafia do ostatniego)
  const above = stats.boxes.slice(setup.boxes + 1).reduce((a, b) => a + b, 0);
  const from = masteredFrom(setup.boxes);

  return (
    <div className="flex flex-col gap-6">
      <BoxBar stats={stats} />

      <label className="flex flex-col gap-1.5">
        <span className="font-bold">{t("learnSetup.boxes", { n: setup.boxes })}</span>
        <input
          type="range"
          min={2}
          max={10}
          step={1}
          value={setup.boxes}
          onChange={(e) => setSetup({ ...setup, boxes: Number(e.target.value) })}
          className="accent-[var(--acc)]"
        />
        <span className="text-sm text-mut">{t("learnSetup.boxesHint")}</span>
        {above > 0 && (
          <span className="text-sm text-acc">{t("learnSetup.clampNote", { n: setup.boxes })}</span>
        )}
      </label>

      <label className="flex flex-col gap-1.5">
        <span className="font-bold">{t("learnSetup.chance", { p: pct })}</span>
        <input
          type="range"
          min={10}
          max={90}
          step={5}
          value={pct}
          onChange={(e) => setSetup({ ...setup, chance: Number(e.target.value) / 100 })}
          className="accent-[var(--acc)]"
        />
        <span className="text-sm text-mut">{t("learnSetup.chanceHint")}</span>
      </label>

      <div className="flex flex-col gap-2">
        <span className="text-sm text-mut">{t("learnSetup.preview")}</span>
        <ul className="flex flex-col gap-1">
          {Array.from({ length: setup.boxes }, (_, i) => {
            const share = setup.chance ** i;
            return (
              <li key={i} className="flex items-center gap-3 text-sm">
                <span className="w-24 shrink-0 text-mut">{t("learn:bar.box", { n: i + 1 })}</span>
                <span className="h-2 flex-1 bg-surf2">
                  <i
                    className="block h-full"
                    style={{ width: `${share * 100}%`, background: boxColor(i + 1, setup.boxes) }}
                  />
                </span>
                <span className="w-14 shrink-0 text-right font-pixel">
                  {share >= 0.01 ? `${Math.round(share * 100)}%` : "<1%"}
                </span>
              </li>
            );
          })}
        </ul>
        <span className="text-sm text-mut">
          {from === setup.boxes
            ? t("learnSetup.masteredOne", { n: setup.boxes })
            : t("learnSetup.mastered", { from, n: setup.boxes })}
        </span>
      </div>

      {error && <Notice kind="error">{error}</Notice>}
      <Button className="self-start" onClick={start} busy={busy}>
        {t("learnSetup.start")}
      </Button>
    </div>
  );
}
