import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useBlocker } from "react-router";
import { deleteQuiz, keepQuiz } from "@/api/quizzes";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";

type Props = { quizId: string; empty: boolean; onKept: () => void };

// wyjscie z edytora pustego szkicu: pytanie "Zachowac pusty quiz?" (Zachowaj / Usun / Zostan)
// przejscia w obrebie quizu (generowanie, podglad) nie sa blokowane
export function EmptyQuizGuard({ quizId, empty, onKept }: Props) {
  const { t } = useTranslation("quiz");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const blocker = useBlocker(
    ({ nextLocation }) =>
      empty &&
      !nextLocation.state?.deleted &&
      !nextLocation.pathname.startsWith(`/quizzes/${quizId}`),
  );
  if (blocker.state !== "blocked") return null;

  async function act(action: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    try {
      await action();
      blocker.proceed?.();
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
    }
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="empty-quiz-title"
      className="fixed inset-0 z-50 grid place-items-center bg-black/60 p-4"
    >
      <div className="flex w-full max-w-md flex-col gap-4 border border-line bg-bg p-5 shadow-ring">
        <h2 id="empty-quiz-title" className="pixel uppercase text-acc">
          {t("empty.title")}
        </h2>
        <p>{t("empty.text")}</p>
        {error && <Notice kind="error">{error}</Notice>}
        <div className="flex flex-wrap gap-2">
          <Button
            busy={busy}
            onClick={() =>
              act(async () => {
                await keepQuiz(quizId);
                onKept();
              })
            }
          >
            {t("empty.keep")}
          </Button>
          <Button
            variant="secondary"
            className="border-bad text-bad"
            disabled={busy}
            onClick={() => act(() => deleteQuiz(quizId))}
          >
            {t("empty.delete")}
          </Button>
          <Button variant="ghost" disabled={busy} onClick={() => blocker.reset?.()}>
            {t("empty.stay")}
          </Button>
        </div>
      </div>
    </div>
  );
}
