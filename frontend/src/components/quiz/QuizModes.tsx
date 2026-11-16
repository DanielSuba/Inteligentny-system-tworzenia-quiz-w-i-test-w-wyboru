import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import type { ModeStatus } from "@/api/modes";
import { getQuiz, updateQuiz, type QuizDetail } from "@/api/quizzes";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";
import { issueText } from "@/modes/issueText";

type Props = { quiz: QuizDetail };

// tryby gry w edytorze: program liczy zgodnosc, autor moze tylko wylaczyc tryb
export function QuizModes({ quiz }: Props) {
  const { t } = useTranslation("play");
  const [modes, setModes] = useState<ModeStatus[]>(quiz.modes);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  // zgodnosc zalezy od pytan: po kazdej zmianie listy pytan pobieramy ja z serwera
  useEffect(() => {
    getQuiz(quiz.id)
      .then((q) => setModes(q.modes))
      .catch(() => null);
  }, [quiz.id, quiz.questions]);

  async function toggle(id: string, off: boolean) {
    const disabled = modes.filter((m) => m.disabled && m.id !== id).map((m) => m.id);
    try {
      const q = await updateQuiz(quiz.id, { disabledModes: off ? [...disabled, id] : disabled });
      setModes(q.modes);
      setMsg({ ok: true, text: t("quizModes.saved") });
    } catch (e) {
      setMsg({ ok: false, text: errorText(e) });
    }
  }

  return (
    <div className="flex flex-col gap-3">
      <p className="text-sm text-mut">{t("quizModes.hint")}</p>
      <ul className="flex flex-col">
        {modes.map((m) => (
          <li
            key={m.id}
            className="flex items-center gap-3 border-b border-dashed border-line py-2"
          >
            <input
              type="checkbox"
              checked={m.possible && !m.disabled}
              disabled={!m.possible}
              onChange={(e) => toggle(m.id, !e.target.checked)}
              aria-label={t("quizModes.toggle", { name: t(`modes.${m.id}.name`) })}
              className="size-4 accent-[var(--acc)]"
            />
            <span className="min-w-0 flex-1">
              <span className="font-bold">{t(`modes.${m.id}.name`)}</span>
              {!m.ready && <span className="pixel ml-2 text-mut uppercase">{t("soon")}</span>}
              <span className="block text-sm">
                {!m.possible ? (
                  <span className="text-bad">
                    {m.issues.map((i) => issueText(t, i)).join("; ")}
                  </span>
                ) : m.disabled ? (
                  <span className="text-mut">{t("quizModes.off")}</span>
                ) : (
                  <span className="text-ok">{t("quizModes.on")}</span>
                )}
              </span>
            </span>
          </li>
        ))}
      </ul>
      {msg && <Notice kind={msg.ok ? "ok" : "error"}>{msg.text}</Notice>}
    </div>
  );
}
