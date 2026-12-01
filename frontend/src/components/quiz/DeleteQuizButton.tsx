import { useState } from "react";
import { useTranslation } from "react-i18next";
import { deleteQuiz } from "@/api/quizzes";
import { errorText } from "@/lib/errors";

type Props = { id: string; title: string; onDeleted: () => void };

// "Usun" z potwierdzeniem w tym samym miejscu (lista quizow, naglowek edytora)
export function DeleteQuizButton({ id, title, onDeleted }: Props) {
  const { t } = useTranslation("quiz");
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function remove() {
    setBusy(true);
    try {
      await deleteQuiz(id);
      onDeleted();
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
    }
  }

  if (!confirm)
    return (
      <button onClick={() => setConfirm(true)} className="text-sm text-mut hover:text-bad">
        {t("list.delete")}
      </button>
    );
  return (
    <span className="flex flex-wrap items-center gap-2 text-sm">
      <span>{error || t("list.deleteConfirm", { title })}</span>
      <button
        onClick={remove}
        disabled={busy}
        className="border border-bad px-2 py-0.5 text-bad disabled:opacity-50"
      >
        {t("list.deleteYes")}
      </button>
      <button onClick={() => setConfirm(false)} className="text-mut hover:text-fg">
        {t("settings.cancel")}
      </button>
    </span>
  );
}
