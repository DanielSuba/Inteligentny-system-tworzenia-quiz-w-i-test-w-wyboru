import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams, useSearchParams } from "react-router";
import { getQuizView, getShared, type QuizView } from "@/api/quizzes";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";
import { issueText } from "@/modes/issueText";
import { JeopardySetup } from "@/modes/jeopardy/JeopardySetup";
import { KahootSetup } from "@/modes/kahoot/KahootSetup";
import { LearnSetup } from "@/modes/solo/LearnSetup";
import { QuizTests } from "@/modes/test/QuizTests";

// ustawienia trybu dla wybranego quizu; kazdy tryb ma wlasny ekran (na razie nauka)
export function ModeSetupPage() {
  const { modeId = "", quizId = "" } = useParams();
  const [params] = useSearchParams();
  const token = params.get("token");
  const { t } = useTranslation("play");
  const [quiz, setQuiz] = useState<QuizView | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    (token ? getShared(token) : getQuizView(quizId))
      .then(setQuiz)
      .catch((e) => setError(errorText(e)));
  }, [quizId, token]);

  if (error) return <Notice kind="error">{error}</Notice>;
  if (!quiz) return <p className="pixel text-mut">{t("common:loading")}</p>;

  const status = quiz.modes.find((m) => m.id === modeId);
  const back = `/play?quiz=${quiz.id}${token ? `&token=${encodeURIComponent(token)}` : ""}`;

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6">
      <header className="flex flex-col gap-1">
        <Link to={back} className="self-start text-sm text-mut hover:text-fg">
          ← {t("title")}
        </Link>
        <p className="pixel uppercase text-mut">
          {t(`modes.${modeId}.name`, { defaultValue: modeId })} · {t("setupTitle")}
        </p>
        <h1 className="text-xl font-bold">{quiz.title}</h1>
      </header>

      {!status ? (
        <Notice kind="error">{t("common:errors.mode_not_found")}</Notice>
      ) : !status.available ? (
        <Notice kind="error">
          {t("pick.notForMode")} {status.issues.map((i) => issueText(t, i)).join("; ")}
        </Notice>
      ) : modeId === "learn" ? (
        <LearnSetup quizId={quiz.id} token={token} />
      ) : modeId === "kahoot" ? (
        <KahootSetup quizId={quiz.id} token={token} />
      ) : modeId === "jeopardy" ? (
        <JeopardySetup quizId={quiz.id} token={token} />
      ) : modeId === "test" ? (
        quiz.isOwner ? (
          <QuizTests quizId={quiz.id} available />
        ) : (
          <Notice kind="info">{t("ownerOnly")}</Notice>
        )
      ) : (
        <Notice kind="info">{t("soon")}</Notice>
      )}
    </div>
  );
}
