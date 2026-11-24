import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";
import { ApiError } from "@/api/client";
import {
  answerTest,
  getAttempt,
  getTestInfo,
  saveAttempt,
  savedAttempt,
  startAttempt,
  type AttemptState,
  type TestInfo,
} from "@/api/linktest";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";
import { LearnQuestion } from "@/modes/solo/LearnQuestion";
import { TestResultView } from "@/modes/test/TestResultView";
import { TestStart } from "@/modes/test/TestStart";

// test z linku (/test/:token): zgoda i nick, pytania bez informacji zwrotnej, wynik na koncu; dziala bez konta
export function TestPage() {
  const { token = "" } = useParams();
  const { t } = useTranslation("linktest");
  const [info, setInfo] = useState<TestInfo | null>(null);
  const [attempt, setAttempt] = useState<string | null>(() => savedAttempt(token));
  const [state, setState] = useState<AttemptState | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  // informacje o tescie i (gdy przegladarka ma token) powrot do rozpoczetego podejscia
  useEffect(() => {
    getTestInfo(token)
      .then(setInfo)
      .catch((e) => setError(errorText(e)));
    const saved = savedAttempt(token);
    if (!saved) return;
    getAttempt(token, saved)
      .then(setState)
      .catch((e) => {
        // podejscie usuniete przez autora: zaczynamy od nowa
        if (e instanceof ApiError && e.status === 404) {
          saveAttempt(token, null);
          setAttempt(null);
        } else setError(errorText(e));
      });
  }, [token]);

  async function start(nickname: string) {
    setBusy(true);
    setError("");
    try {
      const { attemptToken, ...s } = await startAttempt(token, nickname);
      saveAttempt(token, attemptToken);
      setAttempt(attemptToken);
      setState(s);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  async function answer(a: { questionId: string; optionIds?: string[]; odp?: string }) {
    if (!attempt) return;
    setBusy(true);
    setError("");
    try {
      setState(await answerTest(token, attempt, a));
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  if (!info)
    return error ? (
      <Notice kind="error">{error}</Notice>
    ) : (
      <p className="pixel text-mut">{t("common:loading")}</p>
    );

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6">
      {error && <Notice kind="error">{error}</Notice>}
      {state?.result ? (
        <TestResultView r={state.result} nickname={state.nickname} />
      ) : state?.question ? (
        <>
          <div className="flex flex-col gap-2">
            <p className="font-pixel text-[16px] text-mut">
              {t("progress", { n: state.position + 1, total: state.total })}
            </p>
            <div className="flex h-2 gap-0.5" aria-hidden>
              {Array.from({ length: state.total }, (_, i) => (
                <i key={i} className={i < state.position ? "flex-1 bg-acc" : "flex-1 bg-surf2"} />
              ))}
            </div>
          </div>
          <LearnQuestion
            key={state.question.id}
            q={state.question}
            feedback={null}
            busy={busy}
            onAnswer={answer}
          />
        </>
      ) : !info.open ? (
        <Notice kind="info">{t("closed")}</Notice>
      ) : (
        <TestStart info={info} busy={busy} onStart={start} />
      )}
    </div>
  );
}
