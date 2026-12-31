import { useTranslation } from "react-i18next";
import type { JeopardyView } from "@/api/jeopardy";
import { cn } from "@/lib/utils";
import { signed, type Command } from "@/modes/jeopardy/commands";

type Props = { view: JeopardyView; command: Command };

const btn = (on: boolean, look: string) =>
  cn("min-h-11 flex-1 border px-2 text-sm", on ? look : "border-line text-mut hover:text-fg");

// ocena: dobrze/zle przelicza propozycje, a punkty mozna ustawic recznie
export function JudgePanel({ view, command }: Props) {
  const { t } = useTranslation("jeopardy");
  const host = view.host;
  if (!host) return null;
  return (
    <div className="flex flex-col gap-2">
      <h3 className="pixel uppercase">{t("judge.title")}</h3>
      <p className="text-sm text-mut">{t("judge.hint")}</p>
      {!host.rows.length && <p className="text-mut">{t("noAnswers")}</p>}
      <ul className="flex flex-col">
        {host.rows.map((r) => (
          <li
            key={r.playerId}
            className="flex flex-col gap-2 border-b border-dashed border-line py-3"
          >
            <p className="break-words">
              <span className="font-bold">{r.nickname}</span>
              {r.isMain && <span className="text-sm text-acc"> · {t("judge.main")}</span>}
              <span className="block">
                {r.odp || <span className="text-mut">{t("noAnswer")}</span>}
              </span>
            </p>
            <div className="flex flex-wrap gap-x-4 gap-y-2">
              <div
                className="flex min-w-44 flex-1 gap-2"
                role="group"
                aria-label={t("judge.verdict", { name: r.nickname })}
              >
                <button
                  type="button"
                  aria-pressed={r.correct === true}
                  onClick={() => command("judge", { playerId: r.playerId, correct: true })}
                  className={btn(r.correct === true, "border-ok text-ok")}
                >
                  {t("judge.good")}
                </button>
                <button
                  type="button"
                  aria-pressed={r.correct === false}
                  onClick={() => command("judge", { playerId: r.playerId, correct: false })}
                  className={btn(r.correct === false, "border-bad text-bad")}
                >
                  {t("judge.bad")}
                </button>
              </div>
              <div
                className="flex min-w-52 flex-1 gap-2 font-pixel"
                role="group"
                aria-label={t("judge.points", { name: r.nickname })}
              >
                {(
                  [
                    ["minus", -host.minus],
                    ["zero", 0],
                    ["plus", view.value],
                  ] as const
                ).map(([award, points]) => (
                  <button
                    key={award}
                    type="button"
                    aria-pressed={Math.sign(r.points) === Math.sign(points)}
                    onClick={() => command("award", { playerId: r.playerId, award })}
                    className={btn(
                      Math.sign(r.points) === Math.sign(points),
                      points > 0
                        ? "border-ok text-ok"
                        : points < 0
                          ? "border-bad text-bad"
                          : "border-fg text-fg",
                    )}
                  >
                    {signed(points)}
                  </button>
                ))}
              </div>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
