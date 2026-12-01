import { useTranslation } from "react-i18next";
import type { GameView } from "@/api/games";
import { answerColor } from "@/components/quiz/answerLook";

// dopasowanie na ekranie: wiadra; po ujawnieniu elementy w poprawnych wiadrach i pulapki z boku
export function MatchBoard({ view }: { view: GameView }) {
  const { t } = useTranslation("game");
  const q = view.question;
  if (!q) return null;
  const correct = view.reveal?.correctMatches ?? null;
  const traps = correct ? q.options.filter((o) => correct[o.key] === undefined) : [];
  return (
    <div className="flex flex-col gap-3">
      {!correct && (
        <p className="flex flex-wrap gap-2">
          {q.options.map((o) => (
            <span key={o.key} className="border border-line bg-surf2 px-3 py-1">
              {o.text}
            </span>
          ))}
        </p>
      )}
      <ul className="grid gap-3 sm:grid-cols-2">
        {q.buckets.map((b, i) => (
          <li key={i} className="flex flex-col gap-2 border-2 border-line p-3 shadow-ring">
            <span className="font-bold" style={{ color: answerColor(i) }}>
              {b}
            </span>
            {correct && (
              <span className="flex flex-wrap gap-2">
                {q.options
                  .filter((o) => correct[o.key] === i)
                  .map((o) => (
                    <span key={o.key} className="border border-ok px-2 py-0.5 text-ok">
                      {o.text}
                    </span>
                  ))}
              </span>
            )}
          </li>
        ))}
      </ul>
      {traps.length > 0 && (
        <p className="text-sm text-mut">
          {t("play.matchTraps")} {traps.map((o) => o.text).join(", ")}
        </p>
      )}
    </div>
  );
}
