import { useTranslation } from "react-i18next";
import type { GameView } from "@/api/games";
import { answerColor, letters, shapes } from "@/components/quiz/answerLook";
import { MediaView } from "@/components/quiz/MediaView";
import { PixelIcon } from "@/components/ui/PixelIcon";
import { MatchBoard } from "@/modes/kahoot/MatchBoard";
import { Timer } from "@/modes/kahoot/Timer";

type Props = { view: GameView; serverNow: () => number; showOptions?: boolean };

// ekran pytania (wspolny ekran albo wlasne urzadzenie): tresc, media, licznik, odpowiedzi
export function Stage({ view, serverNow, showOptions = true }: Props) {
  const { t } = useTranslation("game");
  const q = view.question;
  if (!q) return null;
  const reveal = view.reveal;
  const total = Math.max(1, reveal?.answers ?? 0);
  return (
    <div className="flex flex-col gap-5">
      <p className="font-pixel text-[16px] text-mut">
        {t("play.question", { n: view.index + 1, total: view.total })}
        {view.phase === "question" && ` · ${t("play.answered", { n: view.answered })}`}
      </p>
      {q.text && <h2 className="text-2xl font-bold text-balance sm:text-3xl">{q.text}</h2>}
      {q.media && <MediaView media={q.media} />}
      {view.phase === "question" && (
        <Timer
          endsAt={view.endsAt}
          limitS={q.timeLimitS}
          paused={view.paused}
          remainingMs={view.remainingMs}
          serverNow={serverNow}
        />
      )}
      {view.paused && <p className="pixel uppercase text-acc">{t("play.paused")}</p>}
      {q.type === "match" && <MatchBoard view={view} />}
      {showOptions && q.type !== "match" && q.options.length > 0 && (
        <ul className="grid gap-3 sm:grid-cols-2">
          {q.options.map((o, i) => {
            const good = reveal?.correctKeys.includes(o.key);
            const n = reveal?.distribution[o.key] ?? 0;
            return (
              <li
                key={o.key}
                className={`flex flex-col gap-1 border bg-surf2 px-4 py-3 shadow-ring ${reveal && !good ? "opacity-50" : ""} ${good ? "border-ok" : "border-line"}`}
              >
                <span className="flex items-center gap-3 text-lg">
                  <span style={{ color: answerColor(i) }}>
                    <PixelIcon name={shapes[i]} scale={3} />
                  </span>
                  <span className="flex-1">{o.text}</span>
                  {good && (
                    <span className="text-ok">
                      <PixelIcon name="check" scale={1} />
                    </span>
                  )}
                  <span className="font-pixel text-[12px] text-mut">{letters[i]}</span>
                </span>
                {reveal && (
                  <span className="flex items-center gap-2 text-sm text-mut">
                    <span className="h-2 flex-1 bg-surf">
                      <i
                        className="block h-full bg-acc"
                        style={{ width: `${(100 * n) / total}%` }}
                      />
                    </span>
                    <span className="w-6 text-right font-pixel">{n}</span>
                  </span>
                )}
              </li>
            );
          })}
        </ul>
      )}
      {reveal && q.type === "open" && (
        <p className="text-lg">
          {t("play.correctWas")} <span className="font-bold text-ok">{reveal.accepted[0]}</span> ·{" "}
          {t("play.correctCount", { n: reveal.correctCount, total: reveal.answers })}
        </p>
      )}
      {reveal?.explanation && <p className="text-mut">{reveal.explanation}</p>}
    </div>
  );
}
