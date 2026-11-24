import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router";
import { listModes, playUrl, type Mode } from "@/api/modes";
import { getQuizView, getShared, type QuizView } from "@/api/quizzes";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";
import { issueText } from "@/modes/issueText";

// zakladka "Graj": lista trybow; z ?quiz= tylko tryby zgodne z wybranym quizem
export function PlayPage() {
  const { t } = useTranslation("play");
  const [params] = useSearchParams();
  const quizId = params.get("quiz");
  const token = params.get("token");
  const [modes, setModes] = useState<Mode[] | null>(null);
  const [quiz, setQuiz] = useState<QuizView | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const loadQuiz = quizId
      ? token
        ? getShared(token)
        : getQuizView(quizId)
      : Promise.resolve(null);
    Promise.all([listModes(), loadQuiz])
      .then(([m, q]) => {
        setModes(m);
        setQuiz(q);
      })
      .catch((e) => setError(errorText(e)));
  }, [quizId, token]);

  if (error) return <Notice kind="error">{error}</Notice>;
  if (!modes) return <p className="pixel text-mut">{t("common:loading")}</p>;

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6">
      <header className="flex flex-col gap-1">
        <h1 className="pixel uppercase">{t("title")}</h1>
        <p className="text-mut">{quiz ? t("forQuiz", { title: quiz.title }) : t("intro")}</p>
        {quiz && (
          <Link to="/play" className="self-start text-sm text-mut hover:text-fg">
            {t("allModes")}
          </Link>
        )}
      </header>

      <ul className="flex flex-col border-t border-line">
        {modes.map((m) => {
          const status = quiz?.modes.find((s) => s.id === m.id);
          const blocked = !m.ready || (status && !status.available);
          const to = quiz ? playUrl(m.id, quiz.id, token) : `/play/${m.id}`;
          return (
            <li
              key={m.id}
              className="flex flex-wrap items-center gap-x-4 gap-y-1 border-b border-line py-4"
            >
              <div className="min-w-0 flex-1 basis-60">
                <p className="font-bold">
                  {t(`modes.${m.id}.name`)}
                  {!m.ready && <span className="pixel ml-2 text-mut uppercase">{t("soon")}</span>}
                </p>
                <p className="text-sm text-mut">{t(`modes.${m.id}.desc`)}</p>
                {m.ownerOnly && <p className="text-sm text-mut">{t("ownerOnly")}</p>}
                {status && !status.available && (
                  <p className="text-sm text-bad">
                    {t("unavailable")}
                    {status.issues.length > 0 &&
                      `: ${status.issues.map((i) => issueText(t, i)).join("; ")}`}
                  </p>
                )}
              </div>
              {!blocked && (
                <Link
                  to={to}
                  className="border border-acc bg-acc px-4 py-2 font-bold text-accfg shadow-ring"
                >
                  {t("choose")}
                </Link>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
