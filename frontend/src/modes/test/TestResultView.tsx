import { useTranslation } from "react-i18next";
import type { TestResult } from "@/api/linktest";
import { PixelIcon } from "@/components/ui/PixelIcon";

// wynik testu; lista poprawnych odpowiedzi tylko gdy autor ja wlaczyl
export function TestResultView({ r, nickname }: { r: TestResult; nickname: string }) {
  const { t } = useTranslation("linktest");
  return (
    <div className="flex flex-col gap-5">
      <header className="flex flex-col gap-1">
        <p className="pixel uppercase text-mut">{t("result.title")}</p>
        <h1 className="text-xl font-bold">{t("result.thanks", { nick: nickname })}</h1>
      </header>
      <p className="font-pixel text-[32px] text-acc">
        {r.score} / {r.maxScore} · {r.pct}%
      </p>
      {r.review ? (
        <ol className="flex flex-col">
          {r.review.map((item, i) => (
            <li key={i} className="flex gap-3 border-b border-dashed border-line py-3">
              <span
                className={`flex w-4 shrink-0 justify-center pt-1 ${item.correct ? "text-ok" : "text-bad"}`}
              >
                <PixelIcon name={item.correct ? "check" : "cross"} scale={1} />
              </span>
              <span className="flex min-w-0 flex-col gap-1">
                <span className="font-bold">{item.text}</span>
                <span className="text-sm text-mut">
                  {t("result.yours", { a: item.yourAnswer.join(", ") || "—" })}
                </span>
                {!item.correct && (
                  <span className="text-sm">
                    {t("result.correct", { a: item.correctAnswers.join(", ") })}
                  </span>
                )}
              </span>
            </li>
          ))}
        </ol>
      ) : (
        <p className="text-sm text-mut">{t("result.noReview")}</p>
      )}
    </div>
  );
}
