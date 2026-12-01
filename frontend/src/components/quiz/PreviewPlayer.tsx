import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { checkAnswer, type CheckResult, type QuizView } from "@/api/quizzes";
import { AnswerButton } from "@/components/quiz/AnswerButton";
import { MatchAnswer } from "@/components/quiz/MatchAnswer";
import { matchText } from "@/components/quiz/matchText";
import { MediaView } from "@/components/quiz/MediaView";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";

type Props = { quiz: QuizView; token?: string };

// podglad quizu jako gracz: pytanie po pytaniu, bez punktacji; odpowiedzi sprawdza serwer
export function PreviewPlayer({ quiz, token }: Props) {
  const { t } = useTranslation("quiz");
  const [n, setN] = useState(0);
  const [picked, setPicked] = useState<string[]>([]);
  const [odp, setOdp] = useState("");
  const [result, setResult] = useState<CheckResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [good, setGood] = useState(0);
  const [done, setDone] = useState(false);

  const total = quiz.questions.length;
  if (!total) return <p className="text-mut">{t("preview.empty")}</p>;

  if (done) {
    return (
      <div className="flex flex-col gap-4">
        <p className="font-pixel text-[24px] text-acc">{t("preview.result", { good, total })}</p>
        <Button className="self-start" onClick={() => restart()}>
          {t("preview.again")}
        </Button>
      </div>
    );
  }

  const q = quiz.questions[n];
  const revealed = result !== null;

  function restart() {
    setN(0);
    setGood(0);
    setDone(false);
    reset();
  }

  function reset() {
    setPicked([]);
    setOdp("");
    setResult(null);
    setError("");
  }

  // wysyla odpowiedz na serwer; wynik zawiera poprawne odpowiedzi i wyjasnienie
  async function send(answer: {
    optionIds?: string[];
    odp?: string;
    matches?: Record<string, number>;
  }) {
    setBusy(true);
    setError("");
    try {
      const res = await checkAnswer(q.id, answer, token);
      setResult(res);
      if (res.correct) setGood((g) => g + 1);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  // klikniecie odpowiedzi: przy jednokrotnym wyborze od razu sprawdza
  function pick(id: string) {
    if (revealed || busy) return;
    if (q.type === "multi") {
      setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]));
    } else {
      setPicked([id]);
      void send({ optionIds: [id] });
    }
  }

  function checkOpen(e: FormEvent) {
    e.preventDefault();
    if (odp.trim()) void send({ odp });
  }

  function next() {
    if (n + 1 >= total) setDone(true);
    else setN(n + 1);
    reset();
  }

  const answerText = !result
    ? ""
    : q.type === "open"
      ? result.accepted[0]
      : q.type === "match"
        ? matchText(q.options, q.buckets, result.correctMatches)
        : q.options
            .filter((o) => result.correctOptionIds.includes(o.id))
            .map((o) => o.text)
            .join(", ");

  return (
    <div className="flex flex-col gap-5">
      <p className="font-pixel text-[16px] text-mut">
        {t("preview.question", { n: n + 1, total })}
      </p>
      <h2 className="text-2xl font-bold text-balance">{q.text}</h2>
      {q.media && <MediaView media={q.media} />}

      {q.type === "match" ? (
        <MatchAnswer
          key={q.id}
          items={q.options}
          buckets={q.buckets}
          busy={busy}
          correct={result?.correctMatches ?? null}
          onSend={(matches) => void send({ matches })}
        />
      ) : q.type === "open" ? (
        <form onSubmit={checkOpen} className="flex flex-col gap-3 sm:flex-row">
          <input
            value={odp}
            onChange={(e) => setOdp(e.target.value)}
            disabled={revealed}
            placeholder={t("preview.answer")}
            aria-label={t("preview.answer")}
            className="min-w-0 flex-1 border border-line bg-surf2 px-3 py-2 text-lg shadow-ring outline-none focus:border-acc"
          />
          {!revealed && (
            <Button type="submit" busy={busy}>
              {t("preview.check")}
            </Button>
          )}
        </form>
      ) : (
        <>
          {q.type === "multi" && !revealed && (
            <p className="text-sm text-mut">{t("preview.multiHint")}</p>
          )}
          <div className={"grid gap-3 sm:grid-cols-2"}>
            {q.options.map((o, i) => (
              <AnswerButton
                key={o.id}
                i={i}
                text={o.text}
                picked={picked.includes(o.id)}
                revealed={revealed}
                good={!!result?.correctOptionIds.includes(o.id)}
                onClick={() => pick(o.id)}
              />
            ))}
          </div>
          {q.type === "multi" && !revealed && (
            <Button
              className="self-start"
              onClick={() => send({ optionIds: picked })}
              busy={busy}
              disabled={!picked.length}
            >
              {t("preview.check")}
            </Button>
          )}
        </>
      )}

      {error && <Notice kind="error">{error}</Notice>}
      {revealed && (
        <div className="flex flex-col gap-3">
          <Notice kind={result?.correct ? "ok" : "error"}>
            {result?.correct ? t("preview.good") : t("preview.bad")}{" "}
            {!result?.correct && t("preview.correctWas", { answer: answerText })}
            {result?.explanation && (
              <span className="mt-1 block text-mut">{result.explanation}</span>
            )}
          </Notice>
          <Button className="self-start" onClick={next}>
            {n + 1 >= total ? t("preview.finish") : t("preview.next")}
          </Button>
        </div>
      )}
    </div>
  );
}
