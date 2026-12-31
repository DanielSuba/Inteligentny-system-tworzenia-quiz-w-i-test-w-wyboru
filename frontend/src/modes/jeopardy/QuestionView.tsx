import { useTranslation } from "react-i18next";
import type { JeopardyView } from "@/api/jeopardy";
import { answerColor, letters, shapes } from "@/components/quiz/answerLook";
import { MediaView } from "@/components/quiz/MediaView";
import { PixelIcon } from "@/components/ui/PixelIcon";
import { cn } from "@/lib/utils";

type Props = {
  view: JeopardyView;
  options?: boolean; // pokazac odpowiedzi do wyboru (gracz ma je w swoim polu)
  mediaHere?: boolean; // dzwiek i wideo na tym urzadzeniu
  big?: boolean;
};

// tresc pytania; po ocenie takze poprawna odpowiedz i wyjasnienie
export function QuestionView({ view, options = true, mediaHere = true, big = false }: Props) {
  const { t } = useTranslation("jeopardy");
  const q = view.question;
  if (!q) return null;
  const main = view.players.find((p) => p.id === view.mainId);
  const reveal = view.reveal;
  return (
    <div className="flex flex-col gap-4">
      <p className="flex flex-wrap items-baseline gap-x-3 text-sm text-mut">
        <span>{view.category}</span>
        <span className="font-pixel text-[16px] text-acc">{view.value}</span>
        {main && <span>{t("mainIs", { name: main.nickname })}</span>}
      </p>
      <h2
        className={cn(
          "font-bold text-balance break-words",
          big ? "text-4xl" : "text-xl sm:text-2xl",
        )}
      >
        {q.text}
      </h2>
      {q.media &&
        (mediaHere || q.media.kind === "image" ? (
          <MediaView media={q.media} />
        ) : (
          <p className="text-sm text-mut">{t("mediaOnScreen")}</p>
        ))}
      {options && q.type !== "match" && q.options.length > 0 && (
        <ul className="grid gap-2 sm:grid-cols-2">
          {q.options.map((o, i) => {
            const good = reveal?.correctKeys.includes(o.key);
            return (
              <li
                key={o.key}
                className={cn(
                  "flex items-center gap-3 border bg-surf2 px-3 py-2 shadow-ring",
                  big && "py-4 text-2xl",
                  good ? "border-ok" : "border-line",
                  reveal && !good && "opacity-50",
                )}
              >
                <span style={{ color: answerColor(i) }}>
                  <PixelIcon name={shapes[i]} scale={2} />
                </span>
                <span className="min-w-0 flex-1 break-words">{o.text}</span>
                {good && (
                  <span className="text-ok">
                    <PixelIcon name="check" scale={1} />
                  </span>
                )}
                <span className="font-pixel text-[12px] text-mut">{letters[i]}</span>
              </li>
            );
          })}
        </ul>
      )}
      {options && q.type === "match" && (
        <ul className="grid gap-2 sm:grid-cols-2">
          {q.buckets.map((b, i) => (
            <li key={i} className="border border-line p-3 shadow-ring">
              <span className="font-bold" style={{ color: answerColor(i) }}>
                {b}
              </span>
              {reveal && (
                <span className="block text-ok">
                  {q.options
                    .filter((o) => reveal.correctMatches[o.key] === i)
                    .map((o) => o.text)
                    .join(", ")}
                </span>
              )}
            </li>
          ))}
          {!reveal && <li className="sm:col-span-2">{q.options.map((o) => o.text).join(" · ")}</li>}
        </ul>
      )}
      {reveal && q.type === "open" && (
        <p className={big ? "text-2xl" : "text-lg"}>
          {t("correctWas")} <span className="font-bold text-ok">{reveal.accepted.join(" / ")}</span>
        </p>
      )}
      {reveal?.explanation && <p className="text-mut">{reveal.explanation}</p>}
    </div>
  );
}
