import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import type { BoardCategory, BoardTopic } from "@/api/jeopardy";
import { playableQuizzes } from "@/api/modes";
import type { Quiz } from "@/api/quizzes";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";
import { cn } from "@/lib/utils";
import { MAX_CATS, toggleTopic, topicOn } from "@/modes/jeopardy/layout";

type Props = {
  cats: BoardCategory[];
  topics: BoardTopic[];
  onChange: (cats: BoardCategory[]) => void;
  onAddQuiz: (quizId: string) => Promise<void>;
};

// wybor tematow, z ktorych powstaja kategorie planszy
export function TopicPicker({ cats, topics, onChange, onAddQuiz }: Props) {
  const { t } = useTranslation("jeopardy");
  const [open, setOpen] = useState(false);
  const full = cats.length >= MAX_CATS;
  const quizzes = [...new Map(topics.map((x) => [x.quizId, x.quizTitle]))];

  return (
    <section className="flex flex-col gap-4 border-t border-line pt-4">
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="pixel mr-auto uppercase">{t("topics.title")}</h2>
        <span className="text-sm text-mut">
          {t("topics.picked", { n: cats.length, max: MAX_CATS })}
        </span>
      </div>
      <p className="text-sm text-mut">{t("topics.hint")}</p>
      {quizzes.map(([quizId, title]) => (
        <fieldset key={quizId} className="min-w-0">
          {/* quiz bez kategorii ma jeden temat o tej samej nazwie: tytul tylko dla czytnika */}
          <legend
            className={cn(
              "text-sm text-mut",
              topics.every((x) => x.quizId !== quizId || x.name === title) && "sr-only",
            )}
          >
            {title}
          </legend>
          {topics
            .filter((x) => x.quizId === quizId)
            .map((x) => {
              const on = topicOn(cats, x);
              return (
                <label
                  key={x.id}
                  className="flex min-h-11 cursor-pointer items-center gap-3 border-b border-dashed border-line py-2 has-disabled:cursor-default has-disabled:opacity-50"
                >
                  <input
                    type="checkbox"
                    checked={on}
                    disabled={!on && full}
                    onChange={() => onChange(toggleTopic(cats, x))}
                    className="size-5 shrink-0 accent-acc"
                  />
                  <span className="min-w-0 flex-1 break-words">{x.name}</span>
                  <span className="shrink-0 text-sm text-mut">
                    {t("topics.questions", { count: x.questionIds.length })}
                  </span>
                </label>
              );
            })}
        </fieldset>
      ))}
      {full && <p className="text-sm text-mut">{t("topics.full")}</p>}
      {open ? (
        <QuizSearch
          skip={quizzes.map(([id]) => id)}
          onPick={onAddQuiz}
          onClose={() => setOpen(false)}
        />
      ) : (
        <Button variant="secondary" className="self-start" onClick={() => setOpen(true)}>
          {t("topics.addQuiz")}
        </Button>
      )}
    </section>
  );
}

type SearchProps = {
  skip: string[];
  onPick: (quizId: string) => Promise<void>;
  onClose: () => void;
};

// lista innych quizow (wlasne i publiczne); klikniecie dodaje ich tematy
function QuizSearch({ skip, onPick, onClose }: SearchProps) {
  const { t } = useTranslation("jeopardy");
  const [q, setQ] = useState("");
  const [list, setList] = useState<Quiz[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let live = true;
    const timer = setTimeout(() => {
      playableQuizzes("jeopardy", q.trim())
        .then((r) => live && setList(r.quizzes))
        .catch((e) => live && setError(errorText(e)));
    }, 250);
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [q]);

  async function pick(id: string) {
    setBusy(true);
    setError("");
    try {
      await onPick(id);
    } catch (e) {
      setError(errorText(e));
    }
    setBusy(false);
  }

  const shown = list?.filter((x) => !skip.includes(x.id));

  return (
    <div className="flex flex-col gap-3 border border-line p-3">
      <div className="flex items-center gap-2">
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder={t("topics.search")}
          aria-label={t("topics.search")}
          className="min-w-0 flex-1 border border-line bg-surf2 px-3 py-2 outline-none focus:border-acc"
        />
        <Button variant="ghost" onClick={onClose}>
          {t("topics.close")}
        </Button>
      </div>
      {error && <Notice kind="error">{error}</Notice>}
      {shown?.length === 0 && <p className="text-sm text-mut">{t("topics.none")}</p>}
      <ul className="flex max-h-72 flex-col overflow-y-auto">
        {shown?.map((x) => (
          <li key={x.id} className="border-b border-dashed border-line">
            <button
              type="button"
              disabled={busy}
              onClick={() => pick(x.id)}
              className="flex min-h-11 w-full items-center gap-3 py-2 text-left hover:text-acc"
            >
              <span className="min-w-0 flex-1 break-words">{x.title}</span>
              <span className="shrink-0 text-sm text-mut">
                {t("topics.questions", { count: x.questionCount })}
              </span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
