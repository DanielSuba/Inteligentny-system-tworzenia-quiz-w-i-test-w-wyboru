import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { GameView, HostEvent } from "@/api/games";
import { letters } from "@/components/quiz/answerLook";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { cmd } from "@/modes/kahoot/commands";

type Props = {
  view: GameView;
  command: (h: HostEvent) => Promise<{ ok: boolean; error?: string }>;
};

// panel hosta: sterowanie gra, ocena pytan otwartych, korekta punktow
export function HostPanel({ view, command }: Props) {
  const { t } = useTranslation("game");
  const [err, setErr] = useState("");
  const host = view.host;

  async function run(h: HostEvent) {
    const res = await command(h);
    setErr(res.ok ? "" : t(`errors.${res.error}`, { defaultValue: res.error }));
  }

  const p = view.phase;
  return (
    <div className="flex flex-col gap-3 border-t border-line pt-4">
      <div className="flex flex-wrap gap-2">
        {p === "lobby" && <Button onClick={() => run(cmd("start"))}>{t("host.start")}</Button>}
        {(p === "reveal" || p === "leaderboard") && (
          <Button onClick={() => run(cmd("next"))}>{t("host.next")}</Button>
        )}
        {p === "question" &&
          (view.paused ? (
            <Button onClick={() => run(cmd("resume"))}>{t("host.resume")}</Button>
          ) : (
            <Button variant="secondary" onClick={() => run(cmd("pause"))}>
              {t("host.pause")}
            </Button>
          ))}
        {p === "question" && (
          <Button variant="secondary" onClick={() => run(cmd("addTime", { seconds: 10 }))}>
            {t("host.addTime")}
          </Button>
        )}
        {(p === "question" || p === "grading") && (
          <Button variant="secondary" onClick={() => run(cmd("skip"))}>
            {t("host.skip")}
          </Button>
        )}
        {p !== "finished" && (
          <Button
            variant="ghost"
            onClick={() => window.confirm(t("host.endConfirm")) && run(cmd("end"))}
          >
            {t("host.end")}
          </Button>
        )}
      </div>
      {host?.answerKey && host.answerKey.length > 0 && (
        <p className="text-sm text-mut">
          {t("host.answerKey", {
            // klucz o0, o1... -> litera odpowiedzi; pytanie otwarte: tekst
            keys: host.answerKey
              .map((k) => {
                const i = view.question?.options.findIndex((o) => o.key === k) ?? -1;
                return i >= 0 ? letters[i] : k;
              })
              .join(", "),
          })}
        </p>
      )}
      {host?.pausedByHostLeave && <Notice kind="info">{t("host.pausedByLeave")}</Notice>}
      {p === "grading" && host && (
        <div className="flex flex-col gap-2">
          <span className="pixel uppercase text-mut">{t("host.grading")}</span>
          <ul className="flex flex-col">
            {host.grading.map((g) => (
              <li
                key={g.playerId}
                className="flex items-center gap-3 border-b border-dashed border-line py-2"
              >
                <span className="w-32 truncate text-mut">{g.nickname}</span>
                <span className="flex-1">{g.odp}</span>
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={g.correct}
                    onChange={(e) =>
                      run(cmd("grade", { playerId: g.playerId, correct: e.target.checked }))
                    }
                    className="size-4 accent-[var(--acc)]"
                  />
                  {t("host.correct")}
                </label>
              </li>
            ))}
          </ul>
          <Button className="self-start" onClick={() => run(cmd("finishGrading"))}>
            {t("host.finishGrading")}
          </Button>
        </div>
      )}
      {err && <Notice kind="error">{err}</Notice>}
    </div>
  );
}
