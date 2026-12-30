import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router";
import { getRating, sendRating, type BlindQuestion, type RatingState } from "@/api/research";
import { Highlighted } from "@/components/generation/Highlighted";
import { ParsedAnswers } from "@/components/generation/ParsedAnswers";
import { rowsFor, toRating, type Answers } from "@/components/research/rubric";
import { RubricForm } from "@/components/research/RubricForm";
import { Progress } from "@/components/research/ui";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";

// slepa ocena: jedno pytanie na raz, bez informacji o modelu i strategii
export function RatingPage() {
  const { id = "" } = useParams();
  const { t, i18n } = useTranslation("research");
  const [state, setState] = useState<RatingState | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const shownAt = useRef(0); // czas oceny liczony od pokazania pytania

  useEffect(() => {
    getRating(id)
      .then((s) => {
        setState(s);
        shownAt.current = performance.now();
      })
      .catch((e) => setError(errorText(e)));
  }, [id]);

  async function save(question: BlindQuestion, answers: Answers) {
    setBusy(true);
    setError("");
    try {
      const spent = performance.now() - shownAt.current;
      setState(await sendRating(id, toRating(question.id, answers, spent)));
      shownAt.current = performance.now();
      window.scrollTo({ top: 0 });
    } catch (e) {
      setError(errorText(e));
    }
    setBusy(false);
  }

  const back = (
    <Link to={`/research/${id}`} className="self-start text-sm text-mut hover:text-fg">
      ← {t("rate.back")}
    </Link>
  );
  if (!state)
    return (
      <div className="flex flex-col gap-4">
        {back}
        {error ? <Notice kind="error">{error}</Notice> : <p>{t("common:loading")}</p>}
      </div>
    );

  const q = state.question;
  return (
    <div className="flex flex-col gap-5">
      {back}
      <div className="flex flex-col gap-2">
        <p className="pixel uppercase text-mut">
          {t(state.round === 1 ? "rate.first" : "rate.second")} · {state.done} / {state.total}
        </p>
        <Progress done={state.done} total={state.total} />
      </div>
      {error && <Notice kind="error">{error}</Notice>}
      {q ? (
        <div className="grid gap-6 lg:grid-cols-2">
          <QuestionView q={q} />
          <RubricForm
            key={`${q.id}-${state.round}`}
            rows={rowsFor(q.hasDistractors)}
            busy={busy}
            onSave={(answers) => save(q, answers)}
          />
        </div>
      ) : (
        <Notice kind="ok">
          {state.nextAt
            ? t("rate.later", {
                date: new Intl.DateTimeFormat(i18n.language, { dateStyle: "long" }).format(
                  new Date(state.nextAt),
                ),
              })
            : t("rate.finished")}
        </Notice>
      )}
    </div>
  );
}

function QuestionView({ q }: { q: BlindQuestion }) {
  const { t } = useTranslation(["research", "quiz", "generate"]);
  return (
    <article className="flex min-w-0 flex-col gap-4">
      <p className="text-sm text-mut">{t(`quiz:types.${q.type}`)}</p>
      <p className="text-lg font-bold">{q.question}</p>
      <ParsedAnswers p={q} />
      {q.explanation && <p className="text-mut">{q.explanation}</p>}
      {q.sourceQuote && (
        <p className="text-sm text-mut">
          {t("generate:review.quote")}: „{q.sourceQuote}”
        </p>
      )}
      <div className="border-l-2 border-line pl-3">
        <p className="mb-1 text-sm text-mut">
          {t(q.material == null ? "rate.topic" : "rate.material")}
        </p>
        <p className="max-h-[28rem] overflow-auto text-sm whitespace-pre-line">
          {q.material == null ? q.topic : <Highlighted text={q.material} quote={q.sourceQuote} />}
        </p>
      </div>
    </article>
  );
}
