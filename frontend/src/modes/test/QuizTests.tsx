import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import {
  createTest,
  deleteTest,
  deleteTestData,
  exportUrl,
  listTests,
  testLink,
  updateTest,
  type QuizTest,
} from "@/api/linktest";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";

type Props = { quizId: string; available: boolean; issues?: string };

// testy z linku w quizie autora: utworz, kopiuj link, zamknij, wyniki, eksport, usun dane
export function QuizTests({ quizId, available, issues }: Props) {
  const { t } = useTranslation("linktest");
  const [tests, setTests] = useState<QuizTest[] | null>(null);
  const [title, setTitle] = useState("");
  const [showAnswers, setShowAnswers] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  useEffect(() => {
    listTests(quizId)
      .then(setTests)
      .catch((e) => setMsg({ ok: false, text: errorText(e) }));
  }, [quizId]);

  async function run(fn: () => Promise<void>, ok?: string) {
    setMsg(null);
    try {
      await fn();
      if (ok) setMsg({ ok: true, text: ok });
    } catch (e) {
      setMsg({ ok: false, text: errorText(e) });
    }
  }

  const replace = (n: QuizTest) =>
    setTests((all) => all?.map((x) => (x.id === n.id ? n : x)) ?? null);

  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm text-mut">{t("owner.hint")}</p>
      {!available ? (
        <Notice kind="info">{t("owner.unavailable", { issues: issues ?? "" })}</Notice>
      ) : (
        <div className="flex flex-col gap-3">
          <Field
            label={t("owner.testTitle")}
            value={title}
            maxLength={120}
            onChange={(e) => setTitle(e.target.value)}
          />
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={showAnswers}
              onChange={(e) => setShowAnswers(e.target.checked)}
              className="size-4 accent-[var(--acc)]"
            />
            {t("owner.showAnswers")}
          </label>
          <Button
            className="self-start"
            onClick={() =>
              run(async () => {
                const n = await createTest(quizId, { title, showAnswers });
                setTests((all) => [n, ...(all ?? [])]);
                setTitle("");
              }, t("owner.created"))
            }
          >
            {t("owner.create")}
          </Button>
        </div>
      )}
      {msg && <Notice kind={msg.ok ? "ok" : "error"}>{msg.text}</Notice>}

      <ul className="flex flex-col">
        {tests?.map((x) => (
          <li key={x.id} className="flex flex-col gap-2 border-b border-dashed border-line py-3">
            <div className="flex flex-wrap items-baseline gap-x-3">
              <span className="font-bold">{x.title}</span>
              <span className={x.status === "open" ? "text-sm text-ok" : "text-sm text-mut"}>
                {t(`owner.${x.status}`)}
              </span>
              <span className="text-sm text-mut">
                {t("owner.counts", {
                  started: x.started,
                  finished: x.finished,
                  n: x.questionCount,
                })}
              </span>
            </div>
            <input
              readOnly
              value={testLink(x.token)}
              aria-label={t("owner.link")}
              onFocus={(e) => e.target.select()}
              className="min-w-0 border border-line bg-surf2 px-2 py-1 text-sm shadow-ring"
            />
            <div className="flex flex-wrap gap-x-4 gap-y-2 text-sm">
              <button
                className="text-acc hover:underline"
                onClick={() =>
                  run(() => navigator.clipboard.writeText(testLink(x.token)), t("owner.copied"))
                }
              >
                {t("owner.copy")}
              </button>
              <Link to={`/tests/${x.id}`} className="text-acc hover:underline">
                {t("owner.analysis")}
              </Link>
              <a href={exportUrl(x.id)} className="text-mut hover:text-fg">
                {t("owner.export")}
              </a>
              <button
                className="text-mut hover:text-fg"
                onClick={() =>
                  run(async () =>
                    replace(
                      await updateTest(x.id, { status: x.status === "open" ? "closed" : "open" }),
                    ),
                  )
                }
              >
                {x.status === "open" ? t("owner.close") : t("owner.reopen")}
              </button>
              <button
                className="text-mut hover:text-fg"
                onClick={() =>
                  run(async () => replace(await updateTest(x.id, { showAnswers: !x.showAnswers })))
                }
              >
                {x.showAnswers ? t("owner.hideAnswers") : t("owner.revealAnswers")}
              </button>
              <button
                className="text-mut hover:text-bad"
                onClick={() =>
                  window.confirm(t("owner.deleteDataConfirm")) &&
                  run(async () => {
                    await deleteTestData(x.id);
                    replace({ ...x, started: 0, finished: 0 });
                  }, t("owner.dataDeleted"))
                }
              >
                {t("owner.deleteData")}
              </button>
              <button
                className="text-mut hover:text-bad"
                onClick={() =>
                  window.confirm(t("owner.deleteConfirm")) &&
                  run(async () => {
                    await deleteTest(x.id);
                    setTests((all) => all?.filter((y) => y.id !== x.id) ?? null);
                  })
                }
              >
                {t("owner.delete")}
              </button>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
