import { useTranslation } from "react-i18next";
import type { GenParsed } from "@/api/generation";
import { answerColor, letters, shapes } from "@/components/quiz/answerLook";
import { PixelIcon } from "@/components/ui/PixelIcon";
import { cn } from "@/lib/utils";

type Answers = Pick<GenParsed, "type" | "options" | "buckets" | "acceptedAnswers">;

// odpowiedzi pytania od modelu: opcje z oznaczona poprawna, warianty albo grupy dopasowania
export function ParsedAnswers({ p }: { p: Answers }) {
  const { t } = useTranslation(["generate", "quiz"]);
  if (p.type === "open")
    return (
      <p className="text-sm">
        <span className="text-mut">{t("review.accepted")}: </span>
        {(p.acceptedAnswers ?? []).join(", ")}
      </p>
    );
  if (p.type === "match") return <MatchGroups p={p} />;
  return (
    <ul className="flex flex-col gap-1">
      {(p.options ?? []).map((o, i) => (
        <li key={i} className={cn("flex items-center gap-2", o.isCorrect ? "text-fg" : "text-mut")}>
          <span style={{ color: answerColor(i) }}>
            <PixelIcon name={shapes[i % 10]} scale={1} />
          </span>
          <span className="font-pixel text-[12px]">{letters[i]}</span>
          {o.text}
          {o.isCorrect && (
            <span className="text-ok">
              <PixelIcon name="check" scale={1} />
            </span>
          )}
        </li>
      ))}
    </ul>
  );
}

// dopasowanie: grupa i jej elementy; na koncu elementy bez grupy (pulapki)
function MatchGroups({ p }: { p: Answers }) {
  const { t } = useTranslation("generate");
  const norm = (s?: string | null) => (s ?? "").trim().toLowerCase();
  const inside = (name: string) =>
    (p.options ?? []).filter((o) => norm(o.bucket) === norm(name)).map((o) => o.text);
  const known = (p.buckets ?? []).map(norm);
  const loose = (p.options ?? []).filter((o) => !known.includes(norm(o.bucket)));
  return (
    <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
      {(p.buckets ?? []).map((b, i) => (
        <div key={i} className="contents">
          <dt style={{ color: answerColor(i) }}>{b}</dt>
          <dd>{inside(b).join(", ") || "—"}</dd>
        </div>
      ))}
      {loose.length > 0 && (
        <div className="contents text-mut">
          <dt>{t("review.decoys")}</dt>
          <dd>{loose.map((o) => o.text).join(", ")}</dd>
        </div>
      )}
    </dl>
  );
}
