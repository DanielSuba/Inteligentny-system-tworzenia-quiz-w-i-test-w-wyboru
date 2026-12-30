import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { quizFrom, type ExperimentDetail } from "@/api/research";
import { select } from "@/components/research/ui";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";

// quiz z pytan eksperymentu do "Testu z linku" (po rowno z kazdej konfiguracji, z jednego zrodla)
export function QuizPanel({ exp }: { exp: ExperimentDetail }) {
  const { t } = useTranslation("research");
  const [sourceKey, setSourceKey] = useState(exp.sources[0].key);
  const [count, setCount] = useState(15);
  const [made, setMade] = useState<{ quizId: string; questions: number } | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const name = exp.sources.find((s) => s.key === sourceKey)?.name ?? "";

  async function make() {
    setBusy(true);
    setError("");
    try {
      setMade(await quizFrom(exp.id, { sourceKey, count, title: name.slice(0, 120) }));
    } catch (e) {
      setError(errorText(e));
    }
    setBusy(false);
  }

  return (
    <>
      <p className="text-sm text-mut">{t("quiz.hint")}</p>
      <div className="grid items-end gap-4 sm:max-w-lg sm:grid-cols-2">
        <label className="flex min-w-0 flex-col gap-1.5 text-sm text-mut">
          {t("quiz.source")}
          <select
            className={select}
            value={sourceKey}
            onChange={(e) => setSourceKey(e.target.value)}
          >
            {exp.sources.map((s) => (
              <option key={s.key} value={s.key}>
                {s.name}
              </option>
            ))}
          </select>
        </label>
        <Field
          label={t("quiz.count")}
          type="number"
          min={5}
          max={50}
          value={count}
          onChange={(e) => setCount(Math.min(50, Math.max(5, Number(e.target.value) || 5)))}
        />
      </div>
      <Button variant="secondary" className="self-start" onClick={make} busy={busy}>
        {t("quiz.make")}
      </Button>
      {error && <Notice kind="error">{error}</Notice>}
      {made && (
        <Notice kind="ok">
          {t("quiz.made", { n: made.questions })}{" "}
          <Link to={`/quizzes/${made.quizId}/edit`} className="text-acc hover:underline">
            {t("quiz.open")}
          </Link>
        </Notice>
      )}
    </>
  );
}
