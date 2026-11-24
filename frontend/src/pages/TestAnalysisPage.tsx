import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router";
import { exportUrl, getAnalysis, type TestAnalysis } from "@/api/linktest";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";
import { cn } from "@/lib/utils";

const fmt = (v: number | null | undefined, digits = 2) => (v == null ? "—" : v.toFixed(digits));

// analiza pytan testu: trudnosc p, dyskryminacja D (od 30 pelnych podejsc), wybor opcji, czas
export function TestAnalysisPage() {
  const { testId = "" } = useParams();
  const { t } = useTranslation("linktest");
  const [a, setA] = useState<TestAnalysis | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getAnalysis(testId)
      .then(setA)
      .catch((e) => setError(errorText(e)));
  }, [testId]);

  if (error) return <Notice kind="error">{error}</Notice>;
  if (!a) return <p className="pixel text-mut">{t("common:loading")}</p>;
  const enough = a.finished >= a.minForD;

  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-6">
      <header className="flex flex-col gap-1">
        <Link
          to={`/quizzes/${a.quizId}/edit`}
          className="self-start text-sm text-mut hover:text-fg"
        >
          ← {t("analysis.back")}
        </Link>
        <p className="pixel uppercase text-mut">{t("analysis.title")}</p>
        <h1 className="text-xl font-bold">{a.title}</h1>
        <p className="text-sm text-mut">
          {t("analysis.attempts", { started: a.started, finished: a.finished })} ·{" "}
          <a href={exportUrl(a.testId)} className="text-acc hover:underline">
            {t("owner.export")}
          </a>
        </p>
      </header>
      {!enough && (
        <Notice kind="info">{t("analysis.tooFew", { n: a.minForD, have: a.finished })}</Notice>
      )}

      <ol className="flex flex-col">
        {a.items.map((it) => {
          const total = it.options.reduce((s, o) => s + o.chosen, 0) || 1;
          return (
            <li key={it.questionId} className="flex flex-col gap-2 border-b border-line py-4">
              <p className="font-bold">
                {it.position + 1}. {it.text}
              </p>
              <dl className="flex flex-wrap gap-x-6 gap-y-1 text-sm">
                {[
                  [t("analysis.p"), fmt(it.p)],
                  [t("analysis.d"), enough ? fmt(it.d) : "—"],
                  [t("analysis.answered"), String(it.answered)],
                  [
                    t("analysis.time"),
                    it.meanMs == null ? "—" : `${(it.meanMs / 1000).toFixed(1)} s`,
                  ],
                ].map(([k, v]) => (
                  <div key={k} className="flex gap-1.5">
                    <dt className="text-mut">{k}:</dt>
                    <dd className="font-pixel">{v}</dd>
                  </div>
                ))}
              </dl>
              {it.options.length > 0 && (
                <ul className="flex flex-col gap-1">
                  {it.options.map((o) => (
                    <li key={o.id} className="flex items-center gap-3 text-sm">
                      <span className={cn("w-40 shrink-0 truncate", o.isCorrect && "text-ok")}>
                        {o.text}
                      </span>
                      <span className="h-2 flex-1 bg-surf2">
                        <i
                          className={cn("block h-full", o.isCorrect ? "bg-ok" : "bg-acc")}
                          style={{ width: `${(100 * o.chosen) / total}%` }}
                        />
                      </span>
                      <span className="w-10 shrink-0 text-right font-pixel">{o.chosen}</span>
                    </li>
                  ))}
                </ul>
              )}
            </li>
          );
        })}
      </ol>
    </div>
  );
}
